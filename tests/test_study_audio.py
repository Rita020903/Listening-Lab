"""Test measurement semantics and failure cases with small synthetic PCM clips."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import study_audio as study

PAGE = dict(id="T01", edition="Demo", cast=["Leo", "Mia"], lines=[
    dict(id="L01", text="Ready?", role="Leo"),
    dict(id="L02", text="Ready?", role="Mia"),
    dict(id="L03", text="Yes!", role="Leo"),
    dict(id="L04", text="What did Leo say?", role=None),
], predicted=[dict(id="L01", role="Leo"), dict(id="L02", role="Leo"), dict(id="L04", role="Mia")])
AUDIO = {"engine": "test", "voices": [
    {"id": "voice1", "name": "Test1", "lang": "en-US"},
    {"id": "voice2", "name": "Test2", "lang": "en-GB"},
]}


def signal(text, voice, wpm):
    # 100 ms, with distinct sample values per route and sentence.
    return (len(text) * 100 + int(voice[-1])).to_bytes(2, "little") * 2205


class AudioStudy(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name)
        mock = patch.object(study.tts, "synth", side_effect=signal)
        self.synth = mock.start()
        self.addCleanup(mock.stop)

    def run_plan(self, row):
        rec = study.render(self.path / "001", row, AUDIO)
        report = dict(engine="test", **study.protocol([row]), summary=study.summary([rec]), rows=[rec])
        self.assertEqual(study.check([row], report, self.path), report["summary"])
        return report

    def test_wrong_role_omission_and_leak_can_produce_valid_wavs(self):
        report = self.run_plan(PAGE)
        self.assertEqual(self.synth.call_count, 6)
        gold, model = report["summary"]["reference"], report["summary"]["predicted"]
        self.assertEqual(gold, dict(plans=1, rendered=1, empty=0, clips=3, tracks=2, duration_ms=900, exact=1))
        self.assertEqual(model, {**gold, "exact": 0})
        self.assertEqual(self.synth.call_args_list[1].args, ("Ready?", "voice2", 150))
        self.assertEqual(self.synth.call_args_list[4].args, ("Ready?", "voice1", 150))

    def test_empty_plan_never_creates_or_passes_a_wav(self):
        row = {**PAGE, "predicted": []}
        model = self.run_plan(row)["summary"]["predicted"]
        self.assertEqual(model, dict(plans=1, rendered=0, empty=1, clips=0, tracks=0, duration_ms=0, exact=0))
        self.assertFalse((self.path / "001" / "predicted").exists())

    def test_reject_duplicates_reordering_and_unknown_voices(self):
        a, b, _ = PAGE["predicted"]
        for plan in ([a, a], [b, a], [dict(a, role="New")], [dict(a, id="Z01")]):
            with self.assertRaises(ValueError):
                study.scripts({**PAGE, "predicted": plan})

    def test_validate_actual_captions_and_track_bytes(self):
        report = self.run_plan(PAGE)
        folder = self.path / "001" / "predicted"
        for name in ("captions.srt", "roles/01.wav", "lesson.wav"):
            path = folder / name
            original = path.read_bytes()
            path.write_bytes(original[:-1] + bytes([original[-1] ^ 1]))
            with self.assertRaises(ValueError):
                study.check([PAGE], report, self.path)
            path.write_bytes(original)

    def test_bind_records_to_plans_and_validate_times_without_audio(self):
        report = self.run_plan(PAGE)
        self.assertEqual(study.check([PAGE], report), report["summary"])
        changed = deepcopy(PAGE)
        changed["lines"][1]["text"] = "Changed"
        with self.assertRaises(ValueError):
            study.check([changed], report)
        report["rows"][0]["reference"]["clips"][1]["start_ms"] += 1
        with self.assertRaises(ValueError):
            study.check([PAGE], report)

    def test_recorded_study(self):
        data = study.read(study.INPUT)
        inputs = data["rows"]
        result = study.check(inputs, study.read(study.REPORT))
        for arm in study.ARMS:
            s = result[arm]
            self.assertEqual(s["plans"], s["rendered"] + s["empty"])
            self.assertLessEqual(s["exact"], s["rendered"])
        self.assertEqual(result["reference"]["exact"], result["reference"]["rendered"])
        self.assertEqual(result["reference"]["clips"], data["summary"]["gold"])
        both_empty = sum(not row["predicted"] and not row["scores"]["gold"] for row in inputs)
        self.assertEqual(result["predicted"]["exact"] + both_empty, data["summary"]["exact"])
