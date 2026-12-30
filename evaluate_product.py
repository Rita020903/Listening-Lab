"""Offline, paired evaluation of the editor's actual extraction and review policy."""
from argparse import ArgumentParser
import json
from pathlib import Path

from listening import material
from study_cases import fixtures


ROOT = Path(__file__).resolve().parent
BEFORE = ROOT / "docs/product-before.json"
# The reference is the complete script after a hypothetical editor's decision.
# A hold never counts as an exact auto-release, even when the draft is correct.
CASES = [
    ("C01", "[Monologue]", "Remember: bring your coat.", "Narrator", "Remember: bring your coat."),
    ("C02", "Monologue", "The rule is simple: stay together.", "Narrator", "The rule is simple: stay together."),
    ("C03", "【独白】", "Bring two things： water and a map.", "Narrator", "Bring two things: water and a map."),
    ("C04", "[Monologue]", "We waited — for a very long time.", "Narrator", "We waited — for a very long time."),
    ("C05", "Monologue", "Meet us at 4:30.", "Narrator", "Meet us at 4:30."),
    ("C06", "[Monologue]", "Narrator: Listen to the wind.", "Narrator", "Listen to the wind."),
    ("C07", "【独白】", "Voice-over — First: find your seat.", "Voice-over", "First: find your seat."),
    ("C08", "[Listening]", "Mia: Leo, we can rest here.", "Mia", "Leo, we can rest here."),
    ("C09", "Audio script", "Guide | Stop at the red sign.", "Guide", "Stop at the red sign."),
    ("C10", "[Monologue]", "Food: apples and pears.", "Narrator", "Food: apples and pears."),
    ("C11", "Monologue", "Mia: We meet at dawn.", "Mia", "We meet at dawn."),
    ("C12", "【独白】", "Listen for the bell.", "Narrator", "Listen for the bell."),
]


def pages():
    for p in fixtures():
        raw = "\n".join(line["raw"] for line in p["lines"])
        gold = [[line["role"], line["text"]] for line in p["lines"] if line["role"]]
        yield p["id"], p["edition"], raw, gold
    for key, marker, phrase, role, text in CASES:
        yield key, "Boundary", f"Unit 1 | A short walk\n{marker}\n{phrase}", [[role, text]]


def evaluate():
    rows = []
    for key, edition, raw, gold in pages():
        [part] = material.parse({"edition": edition, "raw": raw})
        [preview] = material.dedup([], [part])
        observed = [[line["speaker"], line["text"]] for line in preview["lines"]]
        rows.append(dict(id=key, edition=edition, raw=raw, gold=gold, draft=observed,
                         review=preview["label"] == "check", issues=preview["issues"]))
    return rows


def metrics(rows):
    ready = [r for r in rows if not r["review"]]
    exact = sum(r["draft"] == r["gold"] for r in ready)
    return dict(pages=len(rows), exact_release=exact, wrong_release=len(ready)-exact,
                review=len(rows)-len(ready), held_correct=sum(
                    r["draft"] == r["gold"] and bool(r["gold"]) and r["review"] for r in rows))


def compare(old, new):
    def inputs(rows):
        return [(r["id"], r["edition"], r["raw"], r["gold"]) for r in rows]
    if inputs(old) != inputs(new):
        raise ValueError("Input pages or references differ from the baseline")
    risks = {r["id"] for r in old if not r["review"] and r["draft"] != r["gold"]}
    safer = [r for r in new if r["id"] in risks and (r["review"] or r["draft"] == r["gold"])]
    return {
        "study_24": [metrics(old[:24]), metrics(new[:24])],
        "variants_12": [metrics(old[24:]), metrics(new[24:])],
        "all": [metrics(old), metrics(new)],
        "previous_errors": sorted(risks),
        "now_exact": [r["id"] for r in safer if not r["review"]],
        "now_held": [r["id"] for r in safer if r["review"]],
    }


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("--json", action="store_true", help="Print current per-page evidence")
    rows = evaluate()
    result = rows if cli.parse_args().json else compare(json.loads(BEFORE.read_text(encoding="utf-8")), rows)
    print(json.dumps(result, ensure_ascii=False, indent=2))
