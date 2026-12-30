"""Offline regression of the listening study. No weights or voices needed."""
import copy
import json
from collections import Counter
import unittest

import evaluate_model as ev
from study_cases import fixtures


class StudyTests(unittest.TestCase):
    def test_balanced_books_and_repeated_turns(self):
        pages = list(fixtures())
        self.assertEqual(len(set(p["id"] for p in pages)), 24)
        self.assertEqual(Counter(p["edition"] for p in pages), {"Harbor 7": 8, "Meadow 7": 8, "Orbit 8": 8})
        self.assertEqual(sum(bool(l["role"]) for p in pages for l in p["lines"]), 73)
        self.assertEqual(sum(bool(l["text"]) for p in pages for l in p["lines"]), 111)
        for p in pages:
            self.assertEqual(p["category"] == "empty", not any(l["role"] for l in p["lines"]))
            for line in p["lines"]:
                self.assertTrue(line["raw"].endswith(line["text"]))
                self.assertNotIn("~", line["raw"])

    def test_neither_prompt_sees_answers_or_previous_results(self):
        p = next(fixtures())
        old = [ev.messages(p), ev.messages(p, p["lines"][5])]
        for line in p["lines"]:
            line.update(text="HIDDEN", role="HIDDEN", route="HIDDEN", selected=False)
        p.update(extraction="HIDDEN", predicted="HIDDEN")
        self.assertEqual(old, [ev.messages(p), ev.messages(p, p["lines"][5])])

    def test_source_order_and_duplicate_guards(self):
        lines = next(fixtures())["lines"]
        self.assertEqual(ev.selection("L07 L06 L06 L01 L20", lines), ({"L06", "L07"}, ["L06", "L01", "L20"]))
        self.assertEqual(ev.selection("NONE", lines), (set(), []))
        self.assertEqual(ev.selection("xL06 06 L065", lines), (set(), ["unparsed"]))
        self.assertEqual(ev.route(" a. lee ", ["A. Lee"]), "A. Lee")
        self.assertIsNone(ev.route("A. Lee or B. Lin", ["A. Lee", "B. Lin"]))

    def test_extraction_and_routing_have_different_denominators(self):
        def answer(chat, limit):
            return ("L06 L07 L05" if limit == 64 else "Mia", 1)
        first = ev.run(answer)[0]
        self.assertEqual(first["predicted"], [dict(id=k, role="Mia") for k in ("L05", "L06", "L07")])
        s = first["scores"]
        self.assertEqual((s["gold"], s["found"], s["missed"], s["extra"]), (3, 2, 1, 1))
        self.assertEqual((s["routed"], s["correct"], s["wrong"], s["exact"]), (2, 1, 1, 0))

    def test_empty_page_and_unresolved_voice(self):
        rows = ev.run(lambda chat, limit: ("NONE" if limit == 64 else "Unknown", 1))
        self.assertEqual(ev.summarize(rows)["invalid"], 73)
        self.assertEqual(ev.summarize(rows)["exact"], 3)
        self.assertTrue(all(not r["predicted"] for r in rows))

    def test_replay_and_change_detection(self):
        data = json.loads(ev.REPORT.read_text(encoding="utf-8"))
        s = ev.check(data)
        self.assertEqual(s["gold"], s["found"] + s["missed"])
        self.assertEqual(s["gold"], s["routed"] + s["wrong"] + s["invalid"])
        self.assertEqual(s["selected"], s["found"] + s["extra"])
        for field in ("extraction", "predicted", "title"):
            broken = copy.deepcopy(data)
            broken["rows"][0][field] = "L99"
            with self.assertRaises(ValueError):
                ev.check(broken)

    def test_published_parser_on_the_same_unlabelled_pages(self):
        from listening.extract import parse
        held, ready = [], []
        for page in fixtures():
            raw = "\n".join(l["raw"] for l in page["lines"])
            result, = parse(page["edition"], raw)
            if result["issues"]:
                held.append(page["category"])
            else:
                ready.append(page["id"])
                self.assertEqual(result["lines"], [dict(speaker=l["role"], text=l["text"])
                                                  for l in page["lines"] if l["role"]])
        self.assertEqual(len(ready), 15)
        self.assertEqual(Counter(held), {"direction": 3, "continuation": 3, "empty": 3})
