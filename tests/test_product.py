"""No speech or model download is needed for the editor regression."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from demo.adapter import make_store
from listening import extract, tts
from evaluate_product import BEFORE, compare, evaluate


class ProductTests(TestCase):
    def test_all_pages_and_baseline(self):
        rows = evaluate()
        self.assertEqual(rows, json.loads(BEFORE.with_name("product-after.json").read_text(encoding="utf-8")))
        diff = compare(json.loads(BEFORE.read_text(encoding="utf-8")), rows)
        self.assertEqual(diff["now_exact"], ["C01", "C02", "C03", "C04"])
        self.assertEqual(diff["now_held"], ["C10"])
        self.assertEqual(diff["all"][1], dict(pages=36, exact_release=24, wrong_release=0, review=12, held_correct=1))
        rows[2]["raw"] += " changed"
        with self.assertRaises(ValueError):
            compare(json.loads(BEFORE.read_text(encoding="utf-8")), rows)

    def test_sentence_punctuation_never_cuts_off_the_prefix(self):
        for phrase in ("Remember: pack a bag.", "We need one thing: a map.", "We can wait — until noon.",
                       "We meet at 2:40 and leave at 3:15.", "Finally: head back."):
            [item] = extract.parse("Walk", "Unit 1 | A walk\n[Monologue]\n" + phrase)
            self.assertEqual(item["lines"], [dict(speaker="Narrator", text=phrase)])
            self.assertFalse(item["issues"])

    def test_uncertain_name_requires_confirmation_before_audio(self):
        audio = dict(engine="fake", voices=[dict(id="A", name="Voice", lang="en")], message="")
        with TemporaryDirectory() as root, patch.object(tts, "discover", return_value=audio):
            db = make_store(Path(root))
            try:
                [key] = db.ingest({"edition": "Walk", "raw": "Unit 1 | Park\n[Monologue]\nMia: Bring a bag."})["added"]
                draft = next(l for l in db.view()["lessons"] if l["id"] == key)
                self.assertEqual(draft["lines"], [dict(speaker="Narrator", text="Mia: Bring a bag.")])
                with self.assertRaises(ValueError):
                    db.render({"items": [draft]})
                saved = db.save(dict(draft, confirmed=True, lines=[dict(speaker="Mia", text="Bring a bag.")],
                                     routes={"Mia": {"voice": "A", "wpm": 150}}))
                self.assertFalse(saved["issues"])
                self.assertEqual(len(db.render({"items": [saved]})["ids"]), 1)
            finally:
                db.close()
