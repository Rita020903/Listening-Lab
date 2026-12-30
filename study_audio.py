"""Render two independent scripts through Listening Lab and audit their WAV bundles.

--check validates the public measurements against the recorded line plans. Add
--audio-dir to read back the private WAVs as well. Fresh renders need installed
English voices and new output paths. No speech files are distributed.
"""
import argparse
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import re
import wave
import zipfile

from listening import mix, store, tts

DOCS = Path(__file__).resolve().parent / "docs"
INPUT, REPORT = DOCS / "qwen-local.json", DOCS / "audio-local.json"
ARMS = ("reference", "predicted")
WPM, GAP = 150, 300
PAUSE = bytes(2 * round(GAP * tts.RATE / 1000))


def require(condition, msg):
    if not condition:
        raise ValueError(msg)


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def scripts(row):
    """Line IDs preserve repetitions, even when the words and speaker are identical."""
    source = {line["id"]: line["text"] for line in row["lines"]}
    require(len(source) == len(row["lines"]), "Duplicate line ID")
    gold = [line for line in row["lines"] if line["role"] is not None]
    scripts = {}
    for arm, plan in zip(ARMS, (gold, row["predicted"])):
        ids = [item["id"] for item in plan]
        require(ids == [k for k in source if k in ids], "Plan must select known lines once in source order")
        require(all(item["role"] in row["cast"] and source[item["id"]].strip() for item in plan),
                "Unknown voice or blank line")
        scripts[arm] = [dict(id=p["id"], speaker=p["role"], text=source[p["id"]]) for p in plan]
    return scripts


def waveform(path):
    with wave.open(str(path), "rb") as wav:
        require(wav.getparams()[:3] == (1, 2, tts.RATE) and wav.getcomptype() == "NONE", "Bad WAV format")
        n = wav.getnframes()
        pcm = wav.readframes(n)
        require(n > 0 and len(pcm) == n * 2, "Empty or truncated WAV")
        return pcm


def inspect(folder, script, voices, exact):
    """Read the outputs from disk. Both mixes must reconstruct from the clips."""
    if not script:
        require(not folder.exists(), "Unexpected audio for an empty plan")
        return dict(status="empty", exact=False, duration_ms=0, clips=[], tracks=0)

    meta = read(folder / "manifest.json")
    require(len(meta["cues"]) == len(script), "Cue count differs from plan")
    require((meta["rate"], meta["channels"], meta["bits"], meta["gap"]) ==
            (tts.RATE, 1, 16, GAP), "Wrong manifest format")
    by_role = defaultdict(list)
    pieces, captions, clips = [], [], []
    offset, whole = defaultdict(int), 0
    for i, (line, cue) in enumerate(zip(script, meta["cues"]), 1):
        speaker = line["speaker"]
        filename = f"clips/{i:03d}.wav"
        pcm = waveform(folder / filename)
        peak = max(mix.levels(pcm, 32))
        require(peak >= 0.1, "Silent clip")
        start, end = mix.millis(whole // 2), mix.millis((whole + len(pcm)) // 2)
        local = offset[speaker]
        expected = dict(**line, n=i, voice=voices[speaker], wpm=WPM, file=filename,
                        start=start, end=end, peak=peak, roleStart=mix.millis(local // 2),
                        roleEnd=mix.millis((local + len(pcm)) // 2))
        require(all(cue[k] == v for k, v in expected.items()), "Wrong cue, route or timestamp")
        captions.append(f"{i}\n{mix.clock(start)} --> {mix.clock(end)}\n{speaker}: {line['text']}\n")
        pieces.append(pcm)
        by_role[speaker].append(pcm)
        whole += len(pcm) + len(PAUSE)
        offset[speaker] += len(pcm) + len(PAUSE)
        clips.append(dict(id=line["id"], role=speaker, start_ms=start, end_ms=end, peak_pct=peak))

    require((folder / "captions.srt").read_text(encoding="utf-8") == "\n".join(captions), "Wrong captions")
    require(len(meta["roles"]) == len(by_role), "Wrong track count")
    for i, ((speaker, stamps), role) in enumerate(zip(by_role.items(), meta["roles"]), 1):
        filename = f"roles/{i:02d}.wav"
        track = waveform(folder / filename)
        require(role["file"] == filename and role["speaker"] == speaker and role["voice"] == voices[speaker]
                and role["count"] == len(stamps) and role["duration"] == mix.millis(len(track) // 2)
                and track == PAUSE.join(stamps), "Incorrect role track")
    lesson = waveform(folder / "lesson.wav")
    require(lesson == PAUSE.join(pieces) and len(lesson) == 2 * meta["frames"]
            and meta["duration"] == clips[-1]["end_ms"], "Wrong lesson audio or duration")
    files = ["lesson.wav", "captions.srt", "manifest.json"]
    files += [cue["file"] for cue in meta["cues"]] + [track["file"] for track in meta["roles"]]
    with zipfile.ZipFile(folder / "lesson.zip") as package:
        require(sorted(package.namelist()) == sorted(files), "Unexpected bundle contents")
        for name in files:
            require(package.read(name) == (folder / name).read_bytes(), "The bundle differs from the audited output")
    return dict(status="rendered", exact=exact, duration_ms=meta["duration"], clips=clips,
                tracks=len(by_role), pcm_sha256=hashlib.sha256(lesson).hexdigest())


def render(folder, row, system):
    cast = [{"speaker": name} for name in row["cast"]]
    routes = store.routing(cast, system["voices"])
    for cfg in routes.values():
        cfg["wpm"] = WPM
    voices = {speaker: cfg["voice"] for speaker, cfg in routes.items()}
    require(len(set(voices.values())) == len(cast) and all(voices.values()),
            "Install enough distinct English voices for the full cast")
    plans = scripts(row)
    result = dict(id=row["id"], voices=voices)
    for arm, script in plans.items():
        dest = folder / arm
        if script:
            dest.mkdir(parents=True)
            lesson = dict(id=row["id"], rev=1, edition=row["edition"], title=row.get("title", row["id"]),
                          unit=row.get("unit", ""), kind="study", lines=script, routes=routes, gap=GAP)
            for _ in mix.render_steps(dest, lesson, system["engine"], lambda n: None):
                pass
        result[arm] = inspect(dest, script, voices, script == plans["reference"])
    return result


def summary(rows):
    results = {}
    for arm in ARMS:
        plans = [row[arm] for row in rows]
        rendered = sum(p["status"] == "rendered" for p in plans)
        results[arm] = dict(plans=len(plans), rendered=rendered, empty=len(plans) - rendered,
                            clips=sum(len(p["clips"]) for p in plans), tracks=sum(p["tracks"] for p in plans),
                            duration_ms=sum(p["duration_ms"] for p in plans), exact=sum(p["exact"] for p in plans))
    return results


def protocol(rows):
    selected = [{k: r[k] for k in ("id", "edition", "cast", "lines", "predicted")} for r in rows]
    key = json.dumps(selected, ensure_ascii=False, sort_keys=True).encode()
    return dict(rate=tts.RATE, wpm=WPM, gap_ms=GAP, plans_sha256=hashlib.sha256(key).hexdigest())


def check(rows, report, audio_dir=None):
    require(all(report[k] == v for k, v in protocol(rows).items()), "Changed inputs or speech settings")
    require(len(report["rows"]) == len(rows) > 0, "Wrong number of records")
    for n, (row, record) in enumerate(zip(rows, report["rows"]), 1):
        voices = record["voices"]
        require(row["id"] == record["id"] and set(row["cast"]) == set(voices) and all(voices.values())
                and len(set(voices.values())) == len(row["cast"]), "Incorrect page or voice map")
        plans = scripts(row)
        for arm, script in plans.items():
            item = record[arm]
            exact = bool(script) and script == plans["reference"]
            if audio_dir is not None:
                folder = audio_dir / f"{n:03d}" / arm
                require(item == inspect(folder, script, voices, exact), "Local files differ from record")
            require(item["status"] == ("rendered" if script else "empty") and item["exact"] is exact
                    and item["tracks"] == len({l["speaker"] for l in script})
                    and len(item["clips"]) == len(script), "Wrong plan outcome")
            if script:
                require(re.fullmatch("[a-f0-9]{64}", item["pcm_sha256"]), "Invalid audio digest")
            prev = 0
            for i, (clip, line) in enumerate(zip(item["clips"], script)):
                start, end = clip["start_ms"], clip["end_ms"]
                require(clip["id"] == line["id"] and clip["role"] == line["speaker"]
                        and 0.1 <= clip["peak_pct"] <= 100 and start == prev + (GAP if i else 0)
                        and end > start, "Wrong clip or timing")
                prev = end
            require(prev == item["duration_ms"], "Wrong duration")
    require(report["summary"] == summary(report["rows"]), "Wrong totals")
    return report["summary"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=INPUT)
    parser.add_argument("--audio-dir", type=Path)
    parser.add_argument("--report", type=Path, default=REPORT)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--check", action="store_true")
    action.add_argument("--out", type=Path)
    args = parser.parse_args()
    rows = read(args.input)["rows"]
    if args.check:
        result = check(rows, read(args.report), args.audio_dir)
    else:
        if not args.audio_dir or args.audio_dir.exists() or args.out.exists():
            parser.error("Use a new --audio-dir and a new --out report")
        system = tts.discover()
        if not system["voices"]:
            parser.error(system["message"])
        args.audio_dir.mkdir(parents=True)
        with ThreadPoolExecutor(max_workers=3) as pool:
            jobs = [pool.submit(render, args.audio_dir / f"{i:03d}", r, system) for i, r in enumerate(rows, 1)]
            records = [job.result() for job in jobs]
        report = dict(engine=system["engine"], **protocol(rows), summary=summary(records), rows=records)
        result = check(rows, report, args.audio_dir)
        with args.out.open("x", encoding="utf-8") as out:
            out.write(store.encode(report) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
