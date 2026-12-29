"""End-to-end checks with local SQLite and WAV files. Only the TTS device is simulated."""

from base64 import b64encode
from contextlib import contextmanager
from io import BytesIO
import json
from pathlib import Path
import struct
from tempfile import TemporaryDirectory
from threading import Event
from time import monotonic, sleep
import unittest
from unittest.mock import call, patch
import wave
from zipfile import ZipFile

from listening import material, mix, store, tts

DIALOGUE = "Mia: Shall we go to the library?\nLeo: Sure.\nMia: Thank you."
VOICES = [
    {"id": "A", "name": "One", "lang": "en-US"},
    {"id": "B", "name": "Two", "lang": "en-GB"},
]
# Three distinct 100 ms signals let us verify segment order down to the sample.
CLIPS = [struct.pack("<h", value) * 2205 for value in (5000, -9000, 11000)]


def section(edition="Bay 7", body=DIALOGUE):
    return {"edition": edition, "raw": f"Unit 2 | At the library\n[Listening]\n{body}\n[Reading]"}


def upload(suffix, blob):
    return material.decode({"name": "lesson." + suffix, "data": b64encode(blob).decode("ascii")})


def document(xml):
    stream = BytesIO()
    with ZipFile(stream, "w") as archive:
        archive.writestr("word/document.xml", xml)
    return stream.getvalue()


class UploadTests(unittest.TestCase):
    def test_txt_and_docx_preserve_paragraphs_and_line_breaks(self):
        raw = section()["raw"]
        blob = raw.replace("\n", "\r\n").encode("utf-8-sig")
        self.assertEqual(upload("TXT", blob)["raw"], raw)
        docx = document(
            '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
            "<w:body><w:p><w:r><w:t>Mia:</w:t><w:tab/><w:t>Are you ready?</w:t></w:r></w:p>"
            "<w:p><w:r><w:t>Leo: Yes!</w:t><w:br/><w:t>Let's go.</w:t></w:r></w:p>"
            "</w:body></w:document>"
        )
        self.assertEqual(upload("docx", docx)["raw"], "Mia: Are you ready?\nLeo: Yes!\nLet's go.")

    def test_reject_invalid_or_unsupported_materials(self):
        with self.assertRaises(ValueError):
            material.decode({"name": "book.txt", "data": "invalid%"})
        with patch.object(material, "has_pdf", return_value=False):
            with self.assertRaisesRegex(ValueError, "pypdf"):
                upload("pdf", b"%PDF")
        for suffix, blob in [
            ("txt", b"\xff"),
            ("txt", b"x\x00y"),
            ("txt", b"x" * (material.MAX_BYTES + 1)),
            ("docx", b"invalid"),
            ("docx", document('<!DOCTYPE test [<!ENTITY line "text">]><test>&line;</test>')),
            ("exe", b"text"),
        ]:
            with self.subTest(suffix=suffix, size=len(blob)), self.assertRaises(ValueError):
                upload(suffix, blob)


class PipelineTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        audio = {"engine": "say", "voices": VOICES, "message": ""}
        discover = patch.object(tts, "discover", return_value=audio)
        synth = patch.object(tts, "synth", return_value=CLIPS[0])
        self.discover = discover.start()
        self.synth = synth.start()
        self.addCleanup(discover.stop)
        self.addCleanup(synth.stop)
        self.library = store.Store(self.folder, empty=True)
        self.addCleanup(lambda: self.library.close())

    def reopen(self):
        self.library.close()
        self.library = store.Store(self.folder)

    def import_lesson(self, **kwargs):
        added = self.library.ingest(section(**kwargs))["added"]
        return next(x for x in self.library.view()["lessons"] if x["id"] in added)

    def enqueue(self, *lessons):
        return self.library.render({"items": list(lessons)})["ids"]

    def job(self, key):
        return next(job for job in self.library.jobs() if job["id"] == key)

    def wait_for(self, key, status="ready"):
        deadline = monotonic() + 5
        while True:
            job = self.job(key)
            if job["status"] in ("ready", "cancelled", "failed") or monotonic() >= deadline:
                self.assertEqual(job["status"], status, job)
                return job
            sleep(0.01)

    def asset(self, key, name):
        return self.library.file({"id": str(key), "file": name})

    def manifest(self, key):
        return json.loads(self.asset(key, "manifest.json").read_text(encoding="utf-8"))

    @contextmanager
    def pause_synth(self):
        """Hold the worker inside TTS while the foreground edits or cancels."""
        started, release = Event(), Event()

        def block(*args):
            started.set()
            if not release.wait(8):
                raise ValueError("Test timed out waiting for release")
            return CLIPS[0]

        self.synth.side_effect = block
        try:
            yield started
        finally:
            release.set()

    def test_preview_duplicate_and_edition_boundaries(self):
        data = section()
        data["raw"] += "\n" + data["raw"]
        parts = self.library.preview(data)["parts"]
        self.assertEqual([p["label"] for p in parts], ["new", "duplicate"])
        self.assertEqual(self.library.view()["lessons"], [])
        batch = self.library.ingest(data)
        self.assertEqual((len(batch["added"]), batch["duplicates"]), (1, 1))
        self.assertEqual(self.library.ingest(section("ＢＡＹ   7"))["duplicates"], 1)
        other = self.import_lesson(edition="Hill 7")
        self.assertFalse(other["issues"])
        self.assertNotIn(other["id"], batch["added"])
        self.reopen()
        state = self.library.view()
        self.assertEqual(len(state["lessons"]), 2)
        self.assertIn(batch, state["batches"])
        self.assertNotIn("initial", state["lessons"][0])
        with self.assertRaises(OSError):
            store.Store(self.folder)

    def test_monologue_recovery_and_revised_caption_snapshots(self):
        source = {"edition": "A", "raw": "Unit 8 | Park\n[Monologue]\nWe are here in the forest.\n"
                  "Listen to the birds.\nThey sing at dawn."}
        preview = self.library.preview(source)["parts"][0]
        self.assertEqual(preview["label"], "check")
        self.library.ingest(source)
        [lesson] = self.library.view()["lessons"]
        with self.assertRaises(ValueError):
            self.enqueue(lesson)
        with self.assertRaises(ValueError):
            self.library.save(lesson)
        line = lesson["review_lines"][0]
        fixed = list(lesson["lines"])
        fixed.insert(line["position"], {"speaker": line["speaker"], "text": line["text"]})
        saved = self.library.save({**lesson, "lines": fixed, "confirmed": True})
        self.assertEqual(saved["source"], source["raw"])
        self.assertFalse(saved["review_lines"])
        self.assertEqual(len(saved["lines"]), 3)
        first = self.enqueue(saved)[0]
        self.wait_for(first)
        fixed[1] = {"speaker": "Narrator", "text": "Listen to the geese."}
        revised = self.library.save({**saved, "lines": fixed})
        second = self.enqueue(revised)[0]
        self.wait_for(second)
        for job, revision, word in ((first, 2, "birds"), (second, 3, "geese")):
            self.assertEqual(self.manifest(job)["rev"], revision)
            self.assertIn("Listen to the " + word + ".", self.asset(job, "captions.srt").read_text())
        self.assertEqual(self.library.ingest(source)["duplicates"], 1)

    def test_same_position_changed_body_requires_confirmation(self):
        first = self.import_lesson()
        altered = DIALOGUE.replace("Sure.", "Tomorrow?")
        self.assertEqual(
            self.library.preview(section(body=altered))["parts"][0]["label"], "conflict"
        )
        other = self.import_lesson(body=altered)
        self.assertTrue(other["issues"])
        with self.assertRaises(ValueError):
            self.enqueue(other)
        with self.assertRaises(ValueError):
            self.library.save(other)
        with self.assertRaises(ValueError):
            self.library.save({**other, "confirmed": True, "lines": first["lines"]})
        saved = self.library.save({**other, "confirmed": True})
        self.assertFalse(saved["issues"])
        self.assertEqual(saved["rev"], 2)
        self.assertEqual(self.library.ingest(section(body=altered))["duplicates"], 1)

    def test_empty_section_repair_preserves_original_and_current_duplicates(self):
        lesson = self.import_lesson(body="")
        self.assertTrue(lesson["issues"])
        with self.assertRaises(ValueError):
            self.library.save({**lesson, "confirmed": True})
        with self.assertRaises(ValueError):
            self.enqueue(lesson)
        lines = [{"speaker": "Mia", "text": "Here we are."}]
        repaired = self.library.save(
            {
                **lesson,
                "lines": lines,
                "routes": {"Mia": {"voice": "B", "wpm": 130}},
                "confirmed": True,
            }
        )
        self.assertEqual(
            (repaired["rev"], repaired["kind"], repaired["issues"]), (2, "monologue", [])
        )
        self.assertEqual(self.library.save(repaired), repaired)
        self.reopen()
        self.assertEqual(self.library.view()["lessons"], [repaired])
        for text in ("", "Mia: Here we are."):
            self.assertEqual(self.library.ingest(section(body=text))["duplicates"], 1)
        self.wait_for(self.enqueue(repaired)[0])
        self.synth.assert_called_once_with("Here we are.", "B", 130)

    def test_invalid_routes_and_missing_voices(self):
        lesson = self.import_lesson()
        for route in ({"voice": "unknown"}, {"wpm": 99}, {"wpm": 211}, {"wpm": True}):
            routes = {**lesson["routes"], "Leo": {**lesson["routes"]["Leo"], **route}}
            with self.subTest(route=route), self.assertRaises(ValueError):
                self.library.save({**lesson, "routes": routes})
        for change in ({"routes": {}}, {"gap": -1}, {"gap": 5001}, {"gap": False}):
            with self.assertRaises(ValueError):
                self.library.save({**lesson, **change})
        self.discover.return_value = {"engine": "say", "voices": VOICES[:1], "message": ""}
        self.reopen()
        with self.assertRaises(ValueError):
            self.enqueue(lesson)
        self.discover.return_value = {"engine": "none", "voices": [], "message": "No English voice"}
        self.reopen()
        fresh = self.import_lesson(edition="Hill 7")
        self.assertEqual(fresh["routes"]["Mia"]["voice"], "")
        with self.assertRaisesRegex(ValueError, "No English voice"):
            self.enqueue(fresh)
        self.synth.assert_not_called()

    def test_newly_installed_voices_are_assigned_to_existing_lessons(self):
        audio = self.discover.return_value
        self.discover.return_value = {"engine": "none", "voices": [], "message": "No English voice"}
        self.reopen()
        lesson = self.import_lesson()
        self.assertEqual(lesson["routes"]["Mia"]["voice"], "")
        self.discover.return_value = audio
        self.reopen()
        updated = self.library.view()["lessons"][0]
        self.assertEqual(updated["rev"], lesson["rev"] + 1)
        self.assertEqual(updated["routes"]["Leo"]["voice"], "B")
        self.wait_for(self.enqueue(updated)[0])
        self.reopen()
        self.assertEqual(self.library.view()["lessons"][0]["rev"], updated["rev"])

    def test_batch_rollback_and_cancellation(self):
        first = self.import_lesson()
        second = self.import_lesson(edition="Hill 7")
        with self.assertRaises(ValueError):
            self.enqueue(first, first)
        with self.assertRaises(store.Conflict):
            self.enqueue(first, {**second, "rev": 0})
        self.assertEqual(self.library.jobs(), [])
        with self.pause_synth() as started:
            active, queued = self.enqueue(first, second)
            self.assertTrue(started.wait(3))
            self.assertEqual(self.job(active)["status"], "working")
            self.assertEqual(self.job(queued)["status"], "queued")
            with self.assertRaises(store.Conflict):
                self.enqueue(first)
            with self.assertRaises(store.Missing):
                self.asset(active, "lesson.wav")
            self.library.cancel({"id": queued})
            self.wait_for(queued, "cancelled")
            self.library.cancel({"id": active})
            self.assertEqual(self.job(active)["status"], "stopping")
        self.wait_for(active, "cancelled")
        self.synth.assert_called_once()
        self.reopen()
        self.assertFalse(list(self.library.media.iterdir()))
        with self.assertRaises(store.Conflict):
            self.library.cancel({"id": active})

    def test_render_is_a_snapshot_of_the_submitted_revision(self):
        lesson = self.import_lesson()
        with self.pause_synth() as started:
            old = self.enqueue(lesson)[0]
            self.assertTrue(started.wait(3))
            new = self.library.save({**lesson, "gap": 0})
            with self.assertRaises(store.Conflict):
                self.library.save(lesson)
            with self.assertRaises(store.Conflict):
                self.enqueue(lesson)
            current = self.enqueue(new)[0]
        self.wait_for(old)
        self.wait_for(current)
        self.reopen()
        self.assertEqual(self.library.view()["lessons"], [new])
        for key, rev, gap, ms in [(old, 1, 600, 1500), (current, 2, 0, 300)]:
            meta = self.manifest(key)
            self.assertEqual((meta["rev"], meta["gap"], meta["duration"]), (rev, gap, ms))
            self.assertNotIn("snapshot", self.job(key))

    def test_failed_audio_is_not_published_and_can_be_retried(self):
        lesson = self.import_lesson()
        for invalid in (b"", b"x" * 3001, bytes(4410)):
            self.synth.side_effect = [CLIPS[0], invalid]
            key = self.enqueue(lesson)[0]
            failed = self.wait_for(key, "failed")
            self.assertTrue(failed["error"])
            with self.assertRaises(store.Missing):
                self.asset(key, "clips/001.wav")
        self.synth.side_effect = None
        with patch.object(mix, "MAX_SECONDS", 1):
            self.wait_for(self.enqueue(lesson)[0], "failed")
        self.wait_for(self.enqueue(lesson)[0])

    def test_restart_marks_interrupted_job_retryable(self):
        lesson = self.import_lesson()
        key = self.enqueue(lesson)[0]
        self.wait_for(key)
        # Simulate a previous worker interrupted after the last file write.
        with self.library.connect(True) as db:
            db.execute("UPDATE jobs SET status='working',finished=NULL WHERE id=?", (key,))
        self.reopen()
        self.assertTrue(self.wait_for(key, "failed")["error"])
        with self.assertRaises(store.Missing):
            self.asset(key, "lesson.wav")
        self.wait_for(self.enqueue(lesson)[0])

    def test_tracks_timeline_subtitles_and_archive(self):
        lesson = self.import_lesson()
        self.synth.side_effect = CLIPS
        key = self.enqueue(lesson)[0]
        job = self.wait_for(key)
        self.assertEqual((job["done"], job["total"], job["duration"]), (3, 3, 1500))
        self.assertEqual(
            self.synth.call_args_list,
            [
                call("Shall we go to the library?", "A", 150),
                call("Sure.", "B", 150),
                call("Thank you.", "A", 150),
            ],
        )
        meta = self.manifest(key)
        self.assertEqual(meta["frames"], 33075)
        self.assertGreater(max(meta["peaks"]), 0)
        cues = [(c["start"], c["end"], c["voice"]) for c in meta["cues"]]
        self.assertEqual(cues, [(0, 100, "A"), (700, 800, "B"), (1400, 1500, "A")])
        self.assertEqual(
            [(c["roleStart"], c["roleEnd"]) for c in meta["cues"]], [(0, 100), (0, 100), (700, 800)]
        )
        roles = [(r["speaker"], r["count"], r["duration"]) for r in meta["roles"]]
        self.assertEqual(roles, [("Mia", 2, 800), ("Leo", 1, 100)])
        captions = self.asset(key, "captions.srt").read_text(encoding="utf-8").strip()
        self.assertEqual(
            captions,
            (
                "1\n00:00:00,000 --> 00:00:00,100\nMia: Shall we go to the library?\n\n"
                "2\n00:00:00,700 --> 00:00:00,800\nLeo: Sure.\n\n"
                "3\n00:00:01,400 --> 00:00:01,500\nMia: Thank you."
            ),
        )
        pause = bytes(13230 * 2)
        tracks = {
            "lesson.wav": pause.join(CLIPS),
            "roles/01.wav": pause.join(CLIPS[::2]),
            "roles/02.wav": CLIPS[1],
            **{f"clips/{i:03}.wav": clip for i, clip in enumerate(CLIPS, 1)},
        }
        with ZipFile(self.asset(key, "lesson.zip")) as bundle:
            self.assertCountEqual(bundle.namelist(), [*tracks, "captions.srt", "manifest.json"])
            for name in bundle.namelist():
                self.assertEqual(bundle.read(name), self.asset(key, name).read_bytes())
            for name, expected in tracks.items():
                with wave.open(BytesIO(bundle.read(name)), "rb") as wav:
                    self.assertEqual(wav.getparams()[:3], (1, 2, 22050))
                    self.assertEqual(wav.readframes(wav.getnframes()), expected)
        for name in ("../lesson.wav", "clips/999.wav", "/lesson.wav", "listening.sqlite3"):
            with self.assertRaises(store.Missing):
                self.asset(key, name)
