"""Local sentence synthesis, sample-accurate assembly, and portable lesson bundles."""

from array import array
from collections import defaultdict
import json
from pathlib import Path
import sys
import wave
import zipfile

from . import tts

RATE = tts.RATE
MAX_SECONDS = 20 * 60


class Stopped(Exception):
    """The user cancelled this render between lines."""


def write_wav(path, chunks):
    with wave.open(str(path), "wb") as out:
        out.setparams((1, 2, RATE, 0, "NONE", "not compressed"))
        for chunk in chunks:
            out.writeframesraw(chunk)


def millis(frame):
    return round(1000 * frame / RATE)


def clock(ms):
    seconds, frac = divmod(ms, 1000)
    minutes, sec = divmod(seconds, 60)
    hr, minute = divmod(minutes, 60)
    return f"{hr:02d}:{minute:02d}:{sec:02d},{frac:03d}"


def levels(blob, bins):
    """Real peak envelopes. An empty or silent clip must never pass as speech."""
    samples = array("h")
    samples.frombytes(blob)
    if sys.byteorder != "little":
        samples.byteswap()
    width = max(1, len(samples) // bins)
    result = []
    for pos in range(0, len(samples), width):
        part = samples[pos : pos + width]
        peak = max(max(part), -min(part))
        result.append(round(peak * 100 / 32768, 2))
    return result


def render_steps(folder, lesson, engine, progress):
    """Produce one lesson, allowing a browser worker to pause between sentences."""
    folder = Path(folder)
    (folder / "clips").mkdir()
    (folder / "roles").mkdir()
    by_role = defaultdict(list)
    role_frames = defaultdict(int)
    course = []
    frames = 0
    cues = []
    subs = []
    gap = round(lesson["gap"] * RATE / 1000)
    pause = bytes(gap * 2)
    for n, line in enumerate(lesson["lines"], 1):
        speaker = line["speaker"]
        voice = lesson["routes"][speaker]
        progress(n - 1)
        if n > 1:
            yield n - 1
        pcm = tts.synth(line["text"], voice["voice"], voice["wpm"])
        if not pcm or len(pcm) % 2 or len(pcm) < RATE // 10:
            raise ValueError(f"第 {n} 句音频太短或格式异常。")
        length = len(pcm) // 2
        if frames + length + (gap if course else 0) > RATE * MAX_SECONDS:
            raise ValueError("单课合成超过 20 分钟。请拆成多课。")
        envelope = levels(pcm, 32)
        if max(envelope) < 0.1:
            raise ValueError(f"第 {n} 句近乎静音，建议更换音色。")
        if course:
            course.append(pause)
            frames += gap
        if by_role[speaker]:
            by_role[speaker].append(pause)
            role_frames[speaker] += gap
        offset = role_frames[speaker]
        role_frames[speaker] += length
        by_role[speaker].append(pcm)
        filename = f"clips/{n:03d}.wav"
        write_wav(folder / filename, [pcm])
        course.append(pcm)
        start, end = millis(frames), millis(frames + length)
        cues.append(
            dict(
                n=n,
                **line,
                **voice,
                file=filename,
                start=start,
                end=end,
                roleStart=millis(offset),
                roleEnd=millis(offset + length),
                peak=max(envelope),
            )
        )
        subs.append(f"{n}\n{clock(start)} --> {clock(end)}\n{speaker}: {line['text']}\n")
        frames += length
    if not course:
        raise ValueError("没有可合成的台词。")
    progress(len(cues))
    roles = []
    for i, (speaker, chunks) in enumerate(by_role.items(), 1):
        name = f"roles/{i:02d}.wav"
        write_wav(folder / name, chunks)
        roles.append(
            dict(
                speaker=speaker,
                file=name,
                **lesson["routes"][speaker],
                duration=millis(sum(len(c) for c in chunks) // 2),
                count=(len(chunks) + 1) // 2,
            )
        )
    write_wav(folder / "lesson.wav", course)
    (folder / "captions.srt").write_text("\n".join(subs), encoding="utf-8")
    meta = {k: lesson[k] for k in ("id", "rev", "edition", "unit", "title", "kind", "gap")}
    meta.update(
        engine=engine,
        rate=RATE,
        channels=1,
        bits=16,
        duration=millis(frames),
        frames=frames,
        cues=cues,
        roles=roles,
        peaks=levels(b"".join(course), 160),
    )
    with wave.open(str(folder / "lesson.wav"), "rb") as track:
        if track.getnframes() != frames or cues[-1]["end"] != meta["duration"]:
            raise ValueError("时间轴校验失败。")
    (folder / "manifest.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    with zipfile.ZipFile(
        folder / "lesson.zip", "w", compression=zipfile.ZIP_DEFLATED, compresslevel=2
    ) as pack:
        for path in sorted(folder.rglob("*")):
            if path.is_file() and path.name != "lesson.zip":
                pack.write(path, path.relative_to(folder))
    return meta
