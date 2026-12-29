"""从单条听力练习生成本地 WAV，依赖 macOS 自带的 say 和 afconvert。"""

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

SAY = "/usr/bin/say"
CONVERT = "/usr/bin/afconvert"
RATE = 22050


def read_lines(source):
    if not source.is_file():
        raise ValueError("请选择单条练习的 JSON 文件。")
    with source.open("rb") as stream:
        content = stream.read(1_048_577)
    if len(content) > 1_048_576:
        raise ValueError("单个 JSON 文件不得超过 1 MiB。")
    try:
        lesson = json.loads(content.decode("utf-8-sig"))
    except (UnicodeDecodeError, json.JSONDecodeError, RecursionError) as exc:
        raise ValueError("请提供有效的 UTF-8 JSON 文件。") from exc
    lines = lesson.get("lines") if isinstance(lesson, dict) else None
    if not isinstance(lines, list) or not 1 <= len(lines) <= 100:
        raise ValueError("lines 必须包含 1 到 100 行对话。")

    result = []
    for index, row in enumerate(lines, 1):
        if not isinstance(row, dict):
            raise ValueError(f"第 {index} 行缺少角色和台词。")
        speaker, text = row.get("speaker"), row.get("text")
        for key, item, limit in (("speaker", speaker, 80), ("text", text, 1500)):
            if not (isinstance(item, str) and 0 < len(item.strip()) <= limit
                    and item.isprintable()):
                raise ValueError(f"第 {index} 行 {key} 应为非空的单行文本，最多 {limit} 个字符。")
        # 禁止将 say 内嵌控制指令交给语音引擎。
        if "[" in text or "]" in text:
            raise ValueError(f"第 {index} 行台词含方括号，请移除后再试。")
        result.append((speaker.strip(), text.strip()))
    if sum(len(text) for _, text in result) > 15_000:
        raise ValueError("总台词长度不得超过 15000 个字符。")
    return result


def run(args):
    try:
        return subprocess.run(args, check=True, capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=90).stdout
    except subprocess.TimeoutExpired as exc:
        raise ValueError(f"{Path(args[0]).name} 超时，请缩短台词后再试。") from exc
    except subprocess.CalledProcessError as exc:
        raise ValueError(f"{Path(args[0]).name} 执行失败，请检查本机英语声线。") from exc


def select_voices(first, second):
    if not all(os.access(tool, os.X_OK) for tool in (SAY, CONVERT)):
        raise ValueError("此导出方式仅适用于装有 say 及 afconvert 的 macOS。")
    listing = run([SAY, "-v", "?"])
    voices = re.findall(r"^([^\n]+?)\s+en[_-][A-Za-z]+\s+#", listing, re.MULTILINE)
    voices = [v.strip() for v in voices if not v.strip().startswith("-")]
    if not voices:
        raise ValueError("本机没有检测到可用英语声线。")
    if first is None:
        first = next((v for v in ("Samantha", "Daniel", "Karen") if v in voices), voices[0])
    if first not in voices or (second is not None and second not in voices):
        raise ValueError("请使用本机英语声线的准确名称，可运行 say -v '?' 查看。")
    return first, second or first


def render_line(folder, index, text, voice):
    base = folder / str(index)
    script, aiff, wav = (base.with_suffix(ext) for ext in (".txt", ".aiff", ".wav"))
    # 正文仅写入临时文件，避免被解析为命令行参数。
    script.write_text(text, encoding="utf-8")
    run([SAY, "-v", voice, "-o", str(aiff), "-f", str(script)])
    run([CONVERT, "-f", "WAVE", "-d", f"LEI16@{RATE}", "-c", "1", str(aiff), str(wav)])
    with wave.open(str(wav), "rb") as clip:
        if (clip.getnchannels(), clip.getsampwidth(), clip.getframerate()) != (1, 2, RATE):
            raise ValueError(f"第 {index} 行音频格式异常。")
        frames = clip.readframes(clip.getnframes())
        if len(frames) != 2 * clip.getnframes() or not any(frames):
            raise ValueError(f"第 {index} 行未生成有效音频，请检查台词或更换声线。")
    return frames


def export(source, output, voice=None, voice2=None, gap_ms=600):
    if output.suffix.lower() != ".wav":
        raise ValueError("输出文件名须以 .wav 结尾。")
    if os.path.lexists(output):
        raise FileExistsError("输出文件已存在，请换一个文件名。")
    if not 0 <= gap_ms <= 10000:
        raise ValueError("间隔须为 0 到 10000 毫秒。")
    lines = read_lines(source)
    primary, secondary = select_voices(voice, voice2)
    voices = {}
    pause = b"\0\0" * round(RATE * gap_ms / 1000)
    with tempfile.TemporaryDirectory(dir=output.parent.resolve()) as temp:
        folder = Path(temp)
        built = folder / "result.wav"
        with wave.open(str(built), "wb") as result:
            result.setparams((1, 2, RATE, 0, "NONE", "not compressed"))
            for index, (speaker, text) in enumerate(lines, 1):
                if speaker not in voices:
                    voices[speaker] = secondary if len(voices) == 1 else primary
                frames = render_line(folder, index, text, voices[speaker])
                if index > 1:
                    result.writeframesraw(pause)
                result.writeframesraw(frames)
        # 同一卷上以硬链接发布完整文件，遇到同名路径时由系统拒绝覆盖。
        os.link(built, output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="网页导出的单条练习 JSON")
    parser.add_argument("output", type=Path, help="新的 .wav 文件名")
    parser.add_argument("--voice", help="主英语声线，默认优先使用 Samantha")
    parser.add_argument("--voice2", help="对话中第二位出场角色的英语声线")
    parser.add_argument("--gap-ms", type=int, default=600, help="台词间隔，毫秒")
    args = parser.parse_args()
    try:
        export(args.source, args.output, args.voice, args.voice2, args.gap_ms)
    except (ValueError, OSError, wave.Error, EOFError) as exc:
        print(f"导出失败。{exc or '语音引擎生成的音频不完整。'}", file=sys.stderr)
        return 1
    print(f"已保存 {args.output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
