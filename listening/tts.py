"""Offline adapters. Return signed little-endian 16-bit mono PCM, never a placeholder."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from io import BytesIO
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unicodedata
import wave


RATE = 22050
_SAY = "/usr/bin/say"
_CONVERT = "/usr/bin/afconvert"
_ENGLISH = re.compile(r"^(.+?)\s+(en[_-][A-Za-z]{2,3})\s+#", re.MULTILINE)
# Prefer standard voices designed for reading prose. Omit novelty effects.
_READERS = (
    "Samantha",
    "Daniel",
    "Karen",
    "Moira",
    "Tessa",
    "Rishi",
    "Aman",
    "Tara",
    "Alex",
    "Ava",
    "Allison",
    "Serena",
    "Susan",
    "Fiona",
    "Evan",
    "Tom",
    "Zoe",
    "Oliver",
    "Kate",
    "Nicky",
    "Lee",
    "Nathan",
    "Aaron",
    "Matilda",
    "Jamie",
    "Isha",
    "Sangeeta",
    "Veena",
    "Catherine",
    "Noelle",
    "Joelle",
)
# No lesson text, user-selected voice names or paths are interpolated in scripts.
_PS_START = r"""
$ErrorActionPreference = "Stop"
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
Add-Type -AssemblyName System.Speech
$reader = [System.Speech.Synthesis.SpeechSynthesizer]::new()
"""
_PS_VOICES = (
    _PS_START
    + r"""
try {
    $items = @($reader.GetInstalledVoices() | Where-Object {
        $_.Enabled -and $_.VoiceInfo.Culture.TwoLetterISOLanguageName -eq 'en'
    } | ForEach-Object {
        @{ name=$_.VoiceInfo.Name; lang=$_.VoiceInfo.Culture.Name }
    })
    [Console]::Write((ConvertTo-Json -InputObject $items -Compress))
} finally { $reader.Dispose() }
"""
)
_PS_SPEAK = (
    _PS_START
    + r"""
try {
    $job = ConvertFrom-Json -InputObject ([Console]::In.ReadToEnd())
    $reader.SelectVoice([string]$job.voice)
    $reader.Rate = [int]$job.speed
    $format = [System.Speech.AudioFormat.SpeechAudioFormatInfo]::new(
        22050,
        [System.Speech.AudioFormat.AudioBitsPerSample]::Sixteen,
        [System.Speech.AudioFormat.AudioChannel]::Mono
    )
    $reader.SetOutputToWaveFile([string]$job.file, $format)
    $reader.Speak([string]$job.text)
} finally { $reader.Dispose() }
"""
)


@dataclass(frozen=True)
class _Voice:
    id: str
    name: str
    lang: str
    native: str


@dataclass(frozen=True)
class _Backend:
    engine: str
    executable: str
    voices: tuple[_Voice, ...]


def _run(argv: list[str], data: bytes = b"") -> str:
    try:
        result = subprocess.run(
            argv,
            input=data,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=True,
            timeout=45,
            shell=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise ValueError("本机语音合成超时。请缩短台词或更换英语声线。") from exc
    except (OSError, subprocess.CalledProcessError) as exc:
        raise ValueError("本机语音程序调用失败。请检查语音包、文件权限及可用声线。") from exc
    return result.stdout.decode("utf-8-sig", errors="replace")


def _say_voices(raw: str) -> tuple[_Voice, ...]:
    found = {name.strip(): loc.replace("_", "-") for name, loc in _ENGLISH.findall(raw)}
    voices = []
    for name in _READERS:
        if name in found:
            voices.append(_Voice("say-" + name, name, found[name], name))
    return tuple(voices)


def _windows_voices(raw: str) -> tuple[_Voice, ...]:
    entries = json.loads(raw)
    if not isinstance(entries, list):
        return ()
    voices = []
    for row in entries:
        if not isinstance(row, dict):
            continue
        name, lang = row.get("name"), row.get("lang")
        if (
            isinstance(name, str)
            and name
            and name.isprintable()
            and isinstance(lang, str)
            and re.fullmatch(r"en(?:-[A-Za-z]{2,4})?", lang)
        ):
            # Keep the ID stable when Windows reorders its voice list.
            voices.append(_Voice("win-" + name, name, lang, name))
    return tuple(voices)


def _powershell(executable: str, script: str, data: bytes = b"") -> str:
    return _run([executable, "-NoLogo", "-NoProfile", "-NonInteractive", "-Command", script], data)


def _espeak_voices(raw: str) -> tuple[_Voice, ...]:
    tags = set(re.findall(r"^\s*\d+\s+(en(?:-[a-z]+)*)\s+", raw.lower(), re.MULTILINE))
    # Both eSpeak variants support a base language and numbered voice variants.
    us = "en-us" if "en-us" in tags else None
    gb = "en-gb" if "en-gb" in tags else "en" if "en" in tags else None
    base = us or gb
    if base is None:
        return ()
    specs = ((base, "f3"), (gb or base, "m3"), (base, "m1"), (gb or base, "f2"))
    return tuple(
        _Voice(
            "espeak-" + lang + "-" + style,
            "eSpeak " + style.upper(),
            "en-US" if lang == "en-us" else "en-GB",
            lang + "+" + style,
        )
        for lang, style in specs
    )


@lru_cache(maxsize=1)
def _backend() -> _Backend:
    if sys.platform == "emscripten":
        # The optional demo worker loads meSpeak with British and American voices.
        return _Backend("meSpeak", "", _espeak_voices("1 en-us\n2 en\n"))
    if sys.platform == "darwin" and all(os.access(p, os.X_OK) for p in (_SAY, _CONVERT)):
        try:
            voices = _say_voices(_run([_SAY, "-v", "?"]))
            if voices:
                return _Backend("say", _SAY, voices)
        except ValueError:
            pass
    if sys.platform == "win32":
        exe = (
            Path(os.environ.get("SystemRoot", "C:/Windows"))
            / "System32/WindowsPowerShell/v1.0/powershell.exe"
        )
        if exe.is_file():
            try:
                voices = _windows_voices(_powershell(str(exe), _PS_VOICES))
                if voices:
                    return _Backend("windows", str(exe), voices)
            except ValueError:
                pass
    for name in ("espeak-ng", "espeak"):
        path = shutil.which(name)
        if path and (sys.platform != "win32" or path.lower().endswith(".exe")):
            try:
                voices = _espeak_voices(_run([path, "--voices"]))
                if voices:
                    return _Backend("espeak", path, voices)
            except ValueError:
                pass
    return _Backend("none", "", ())


def discover() -> dict:
    """Use a fresh public view of the cached local installation."""
    backend = _backend()
    count = len(backend.voices)
    if count:
        message = (
            f"检测到 {count} 个英语声线。" if count > 1 else "仅有一个英语声线，角色将共用音色。"
        )
    elif sys.platform == "darwin":
        message = "未发现可用英语声线。请安装 Samantha 或 Daniel，或配置 eSpeak NG，再重启服务。"
    elif sys.platform == "win32":
        message = "请安装 Windows System.Speech 可用的英语声线，或配置 eSpeak NG 后重启服务。"
    else:
        message = "未发现本机英语语音引擎。请安装带英语声线的 espeak-ng 或 espeak 后重启服务。"
    return {
        "engine": backend.engine,
        "voices": [{"id": v.id, "name": v.name, "lang": v.lang} for v in backend.voices],
        "message": message,
    }


def _read_pcm(wav: Path | BytesIO) -> bytes:
    try:
        with wave.open(str(wav) if isinstance(wav, Path) else wav, "rb") as stream:
            if (
                stream.getnchannels(),
                stream.getsampwidth(),
                stream.getframerate(),
                stream.getcomptype(),
            ) != (1, 2, RATE, "NONE"):
                raise ValueError("本机语音程序输出格式不兼容。需要 22050 Hz 单声道 16 位 PCM。")
            count = stream.getnframes()
            if count > RATE * 240:
                raise ValueError("单条录音超过四分钟，请缩短台词。")
            frames = stream.readframes(count)
    except (OSError, wave.Error, EOFError) as exc:
        raise ValueError("语音程序未写出可读的 WAV 音频。请检查可用声线。") from exc
    if len(frames) != count * 2 or not any(frames):
        raise ValueError("本机声线未生成有效语音，请确认已安装该声线，或换一个声线重试。")
    return frames


def synth(text: str, voice_id: str, wpm: int) -> bytes:
    """Synthesize exactly one spoken line without speaking its role or metadata."""
    if not isinstance(text, str) or not text.isprintable() or not 0 < len(text.strip()) <= 1500:
        raise ValueError("台词须为 1 至 1500 字的可打印单行文本。")
    text = text.strip()
    normalized = unicodedata.normalize("NFKC", text)
    if not re.search("[A-Za-z0-9]", normalized) or any(c in normalized for c in "[]{}<>\\"):
        raise ValueError("请提供英语台词，移除语音指令和控制符。")
    if type(wpm) is not int or not 100 <= wpm <= 210:
        raise ValueError("语速须为 100 到 210 的整数。")
    backend = _backend()
    if not backend.voices:
        raise ValueError(discover()["message"])
    voice = next((v for v in backend.voices if v.id == voice_id), None)
    if not voice:
        raise ValueError("请重新选择本机已安装的英语声线。")
    if backend.engine == "meSpeak":
        try:
            from js import listeningWav

            wav_data = listeningWav(text, voice.native, wpm)
        except Exception as exc:
            raise ValueError("语音合成失败，请缩短台词或更换声线。") from exc
        if wav_data is None:
            raise ValueError("未能加载浏览器语音引擎，请检查网络后重试。")
        return _read_pcm(BytesIO(wav_data.to_py()))
    with TemporaryDirectory(prefix="listening-line-") as folder:
        folder = Path(folder)
        wav = folder / "voice.wav"
        if backend.engine == "say":
            source, aiff = folder / "line.txt", folder / "voice.aiff"
            source.write_text(text, encoding="utf-8")
            _run(
                [
                    backend.executable,
                    "-v",
                    voice.native,
                    "-r",
                    str(wpm),
                    "-o",
                    str(aiff),
                    "-f",
                    str(source),
                ]
            )
            _run([_CONVERT, "-f", "WAVE", "-d", f"LEI16@{RATE}", "-c", "1", str(aiff), str(wav)])
        elif backend.engine == "windows":
            # System.Speech accepts coarse relative steps, not a WPM target.
            payload = json.dumps(
                dict(voice=voice.native, speed=round((wpm - 155) / 13), text=text, file=str(wav)),
                ensure_ascii=True,
            ).encode("ascii")
            _powershell(backend.executable, _PS_SPEAK, payload)
        elif backend.engine == "espeak":
            _run(
                [
                    backend.executable,
                    "-v",
                    voice.native,
                    "-s",
                    str(wpm),
                    "-b",
                    "1",
                    "-w",
                    str(wav),
                    "--stdin",
                ],
                text.encode("utf-8"),
            )
        else:
            raise ValueError("没有可用的本机语音引擎。")
        return _read_pcm(wav)
