"""Run a pinned local checkpoint or independently rescore the recorded chats."""
import argparse
from datetime import datetime, timezone
import hashlib
from importlib.metadata import version
import json
import os
from pathlib import Path
import re
import time

from study_cases import fixtures

REPORT = Path(__file__).resolve().parent / "docs" / "qwen-local.json"
MODEL = "Qwen2.5-1.5B-Instruct"
REVISION = "8b403126fc14f14cfc99bb4cfa72ecbc129ea677"
WEIGHTS = "0979f33d1bc58afcf696d13f57977644e7b11a6f0eec3e631d8e9463d18c0717"
EXTRACT = """You edit English listening recordings. Select only lines to be read aloud in the listening script or monologue. Include narration, repeated turns and indented continuations. A command spoken inside the story counts. Exclude warm-ups, headings, page and track numbers, instructions to students, questions after the script, exercises and answer keys, even with speaker names. 听力原文 starts the script. 问题, 练习 and 答案 end it. Return only the line IDs in page order separated by spaces. If the recording text is missing, return NONE."""
ROUTE = """Assign the highlighted line to its speaking voice, assuming it will be recorded. The label before a colon, vertical bar or dash identifies the speaker. Use the full printed name including initials. A person addressed is not the speaker. An indented continuation or empty speaker cell keeps the last speaker. An unlabelled monologue uses Narrator. Reply with exactly one name from the voice list and nothing else."""


def protocol():
    return dict(checkpoint="mlx-community/" + MODEL + "-4bit", revision=REVISION, weights_sha256=WEIGHTS,
                system=dict(extract=EXTRACT, route=ROUTE), max_tokens=dict(extract=64, route=16),
                temperature=0, tools=False, attempts=1, history="none")


def messages(page, line=None):
    text = page["edition"] + "\n" + "\n".join(r["id"] + "  " + r["raw"] for r in page["lines"])
    if line is None:
        user = text + "\nRead aloud (IDs only):"
    else:
        user = (text + "\nVoice list: " + ", ".join(page["cast"]) +
                "\nHighlighted line: " + line["id"] + "  " + line["raw"] + "\nSpeaker:")
    return [dict(role="system", content=EXTRACT if line is None else ROUTE), dict(role="user", content=user)]


def selection(raw, lines):
    # Read distinct line IDs only. The source, not generation order, sets the timeline.
    eligible = {l["id"] for l in lines if l["text"]}
    ids = re.findall(r"(?<!\w)L[0-9]{2}(?!\w)", raw.upper())
    noise = [code for i, code in enumerate(ids) if code not in eligible or code in ids[:i]]
    if not ids and raw.strip().upper() != "NONE":
        noise.append("unparsed")
    return set(ids) & eligible, noise


def route(raw, cast):
    return next((name for name in cast if name.casefold() == raw.strip().casefold()), None)


def score(page):
    lines = page["lines"]
    gold = [l for l in lines if l["role"]]
    selected = [l for l in lines if l["selected"]]
    found = sum(l["selected"] for l in gold)
    routed = sum(l["role"] == l["route"] for l in gold)
    invalid = sum(l["route"] is None for l in gold)
    correct = sum(l["role"] == l["route"] and l["selected"] for l in gold)
    ref = [dict(id=l["id"], role=l["role"]) for l in gold]
    return dict(pages=1, gold=len(gold), selected=len(selected), found=found, missed=len(gold)-found,
                extra=len(selected)-found, routed=routed, wrong=len(gold)-routed-invalid, invalid=invalid,
                correct=correct, exact=int(ref == page["predicted"]),
                extract_exact=int(len(gold) == found == len(selected)))


def summarize(rows):
    return {key: sum(p["scores"][key] for p in rows) for key in rows[0]["scores"]}


def run(predict):
    rows = []
    for page in fixtures():
        lines = page["lines"]
        def ask(line=None):
            raw, ms = predict(messages(page, line), 64 if line is None else 16)
            if not isinstance(raw, str) or type(ms) is not int or ms < 0:
                raise ValueError("Invalid model record")
            return raw, ms
        page["extraction"], page["ms"] = ask()
        picks, page["noise"] = selection(page["extraction"], lines)
        for line in lines:
            answer, ms = ask(line) if line["text"] else (None, None)
            line.update(selected=line["id"] in picks, answer=answer, ms=ms,
                        route=route(answer, page["cast"]) if answer is not None else None)
        page["predicted"] = [dict(id=l["id"], role=l["route"]) for l in lines if l["selected"] and l["route"]]
        page["scores"] = score(page)
        rows.append(page)
    return rows


def check(report):
    if report["protocol"] != protocol():
        raise ValueError("Different checkpoint or prompt settings")
    def responses():
        for p in report["rows"]:
            yield p["extraction"], p["ms"]
            for line in p["lines"]:
                if line["text"]:
                    yield line["answer"], line["ms"]
    records = iter(responses())
    try:
        rows = run(lambda *_: next(records))
    except StopIteration:
        raise ValueError("Missing model output") from None
    if rows != report["rows"] or summarize(rows) != report["summary"]:
        raise ValueError("Sources, answers, plans or totals do not match")
    return report["summary"]


def local_predictor(path):
    path = path.resolve(strict=True)
    digest = hashlib.sha256()
    with (path / "model.safetensors").open("rb") as weights:
        for chunk in iter(lambda: weights.read(1024 * 1024), b""):
            digest.update(chunk)
    if digest.hexdigest() != WEIGHTS:
        raise ValueError("Expected the pinned local checkpoint")
    os.environ["HF_HUB_OFFLINE"] = "1"
    from mlx_lm import generate, load
    from mlx_lm.sample_utils import make_sampler
    model, tokenizer = load(str(path), trust_remote_code=False)
    sampler = make_sampler(temp=0.0)

    def predict(chat, limit):
        tokens = tokenizer.apply_chat_template(chat, tokenize=True, add_generation_prompt=True)
        start = time.perf_counter()
        raw = generate(model, tokenizer, prompt=tokens, max_tokens=limit, sampler=sampler, verbose=False)
        return raw, round(1000 * (time.perf_counter() - start))

    return predict


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--check", type=Path, nargs="?", const=REPORT)
    group.add_argument("--model-dir", type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    if bool(args.out) != bool(args.model_dir) or (args.out and args.out.exists()):
        parser.error("Run with --model-dir and a new --out file, or use --check [report]")
    if args.check:
        data = json.loads(args.check.read_text(encoding="utf-8"))
    else:
        rows = run(local_predictor(args.model_dir))
        data = dict(protocol=protocol(), environment={k: version(k) for k in ("mlx", "mlx-lm", "transformers")},
                    utc=datetime.now(timezone.utc).isoformat(timespec="seconds"), summary=summarize(rows), rows=rows)
    print(json.dumps(check(data), indent=2))
    if args.out:
        with args.out.open("x", encoding="utf-8") as file:
            json.dump(data, file, ensure_ascii=False, separators=(",", ":"))
            file.write("\n")


if __name__ == "__main__":
    main()
