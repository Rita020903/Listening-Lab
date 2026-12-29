"""End-to-end loopback API tests with real SQLite, worker, mixer and downloads."""

from base64 import b64encode
from http.client import HTTPConnection
from io import BytesIO
import json
from tempfile import TemporaryDirectory
from threading import Event, Thread
from time import monotonic, sleep
import unittest
from unittest.mock import patch
import wave
from zipfile import ZipFile

from listening import tts
from listening.server import MAX_BODY, Server


AUDIO = {
    "engine": "test",
    "voices": [
        {"id": "test-a", "name": "Alex", "lang": "en-US"},
        {"id": "test-b", "name": "Blair", "lang": "en-GB"},
    ],
    "message": "",
}
PCM = b"\x00\x20\x00\xe0" * (tts.RATE // 10)
POST_HEADERS = {"X-Listening": "1", "Content-Type": "application/json"}


def reference(lesson):
    return {"id": lesson["id"], "rev": lesson["rev"]}


class HttpTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        discover = patch.object(tts, "discover", return_value=AUDIO)
        synth = patch.object(tts, "synth", return_value=PCM)
        discover.start()
        self.addCleanup(discover.stop)
        self.synth = synth.start()
        self.addCleanup(synth.stop)
        server = Server(0, temp.name)
        self.addCleanup(server.server_close)
        self.port = server.server_port
        thread = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True)
        thread.start()
        self.addCleanup(thread.join, 2)
        self.addCleanup(server.shutdown)

    def request(self, method, path, *, body=None, headers=None, expected=200):
        conn = HTTPConnection("127.0.0.1", self.port, timeout=5)
        try:
            conn.request(method, path, body=body, headers=headers or {})
            reply = conn.getresponse()
            data = reply.read()
            self.assertEqual(reply.status, expected, (method, path, data[:200]))
            if method == "HEAD":
                self.assertEqual(data, b"")
            else:
                self.assertEqual(int(reply.headers["Content-Length"]), len(data))
            return reply.headers, data
        finally:
            conn.close()

    def get(self, path="/api/view"):
        return json.loads(self.request("GET", path)[1])

    def post(self, path, payload, expected=200):
        headers = {**POST_HEADERS, "Origin": f"http://127.0.0.1:{self.port}"}
        _, data = self.request(
            "POST", "/api/" + path, body=json.dumps(payload), headers=headers, expected=expected
        )
        result = json.loads(data)
        if expected >= 400:
            self.assertTrue(result["error"])
        return result

    def wait_for(self, job_id, status):
        until = monotonic() + 5
        while True:
            job = next(j for j in self.get("/api/jobs") if j["id"] == job_id)
            if job["status"] in ("ready", "failed", "cancelled") or monotonic() > until:
                self.assertEqual(job["status"], status, job)
                self.assertNotIn("snapshot", job)
                return job
            sleep(0.01)

    def render(self, lesson=None):
        lesson = lesson or self.get()["lessons"][0]
        (job_id,) = self.post("render", {"items": [reference(lesson)]}, 202)["ids"]
        job = self.wait_for(job_id, "ready")
        self.assertEqual(job["done"], len(lesson["lines"]))
        self.assertEqual(job["rev"], lesson["rev"])
        return f"/api/file?id={job_id}"

    def test_view_decode_parse_then_import(self):
        view = self.get()
        self.assertEqual(len(view["examples"]), 3)
        self.assertEqual(len(view["lessons"]), 8)
        self.assertEqual(view["jobs"], [])
        self.assertEqual(view["audio"]["voices"], AUDIO["voices"])
        self.assertNotIn("initial", view["lessons"][0])
        raw = "Unit 9 | A trip\n[Listening]\nNora: Are you ready?\nFinn: Yes.\n[Questions]\n1. Why?"
        upload = {"name": "郊游.txt", "data": b64encode(raw.encode("utf-8-sig")).decode()}
        decoded = self.post("decode", upload)
        self.assertEqual(decoded["raw"], raw)
        book = {"edition": "Field 7", **decoded}
        (part,) = self.post("parse", book)["parts"]
        self.assertEqual(part["label"], "new")
        self.assertEqual([line["text"] for line in part["lines"]], ["Are you ready?", "Yes."])
        self.assertEqual(self.get()["lessons"], view["lessons"])
        (new_id,) = self.post("import", book)["added"]
        self.assertEqual(self.post("import", book)["duplicates"], 1)
        after = self.get()
        self.assertEqual(len(after["lessons"]), 9)
        self.assertEqual(after["lessons"][-1]["id"], new_id)
        self.assertEqual(after["batches"][0]["added"], [])
        changed = dict(book, raw=raw.replace("Yes.", "Almost."))
        self.assertEqual(self.post("parse", changed)["parts"][0]["label"], "conflict")

    def test_repair_required_before_batch_render(self):
        lessons = self.get()["lessons"]
        (missing,) = [item for item in lessons if item["issues"]]
        self.assertEqual(missing["title"], "The missing notebook")
        self.post("render", {"items": [reference(lessons[0]), reference(missing)]}, 400)
        self.assertEqual(self.get("/api/jobs"), [])
        correction = {
            **reference(missing),
            "lines": [
                {"speaker": "Rae", "text": "Did you find my notebook?"},
                {"speaker": "Eli", "text": "Here it is."},
            ],
            "routes": {
                "Rae": {"voice": "test-b", "wpm": 135},
                "Eli": {"voice": "test-a", "wpm": 155},
            },
            "gap": 350,
        }
        self.post("save", correction, 400)
        correction["confirmed"] = True
        saved = self.post("save", correction)
        self.assertEqual(saved["rev"], missing["rev"] + 1)
        self.assertEqual(saved["issues"], [])
        self.assertEqual(saved["kind"], "dialogue")
        self.assertEqual(saved["source"], missing["source"])
        self.post("save", correction, 409)
        self.post("render", {"items": [reference(missing)]}, 409)
        url = self.render(saved)
        manifest = self.get(url + "&file=manifest.json")
        self.assertEqual(manifest["gap"], 350)
        self.assertEqual([role["voice"] for role in manifest["roles"]], ["test-b", "test-a"])
        self.assertEqual([cue["wpm"] for cue in manifest["cues"]], [135, 155])
        self.assertEqual(manifest["cues"][1]["start"] - manifest["cues"][0]["end"], 350)
        _, bundle = self.request("GET", url + "&file=lesson.zip")
        with ZipFile(BytesIO(bundle)) as archive:
            self.assertIsNone(archive.testzip())
            self.assertEqual(json.loads(archive.read("manifest.json")), manifest)
            self.assertIn("Eli: Here it is.", archive.read("captions.srt").decode())
            for name in ("lesson.wav", "clips/001.wav", "roles/02.wav"):
                self.assertEqual(archive.read(name), self.request("GET", url + "&file=" + name)[1])

    def test_preview_is_wav_and_does_not_enqueue(self):
        voice = {"voice": "test-a", "wpm": 160}
        self.post("preview", dict(voice, text="<speak>Hi</speak>"), 400)
        self.synth.assert_not_called()
        payload = dict(voice, text="Hello there.")
        headers, data = self.request(
            "POST", "/api/preview", headers=POST_HEADERS, body=json.dumps(payload)
        )
        self.assertEqual(headers.get_content_type(), "audio/wav")
        with wave.open(BytesIO(data), "rb") as wav:
            self.assertEqual(
                (wav.getnchannels(), wav.getsampwidth(), wav.getframerate()), (1, 2, tts.RATE)
            )
            self.assertEqual(wav.readframes(wav.getnframes()), PCM)
        self.synth.assert_called_once_with("Hello there.", "test-a", 160)
        self.assertEqual(self.get("/api/jobs"), [])

    def test_stream_ranges_and_head(self):
        url = self.render()
        headers, data = self.request("GET", url)
        size = len(data)
        self.assertEqual(headers["Accept-Ranges"], "bytes")
        self.assertEqual(headers.get_content_type(), "audio/wav")
        self.assertEqual(data[:4], b"RIFF")
        self.assertNotIn("Content-Disposition", headers)
        head, _ = self.request("HEAD", url)
        self.assertEqual(int(head["Content-Length"]), size)
        for fragment, start, end in [
            ("0-3", 0, 3),
            ("17-", 17, size - 1),
            ("-10", size - 10, size - 1),
            (f"{size - 3}-{size + 50}", size - 3, size - 1),
        ]:
            with self.subTest(fragment=fragment):
                result, piece = self.request(
                    "GET", url, headers={"Range": "bytes=" + fragment}, expected=206
                )
                self.assertEqual(result["Content-Range"], f"bytes {start}-{end}/{size}")
                self.assertEqual(piece, data[start : end + 1])
        for fragment in ["2-1", f"{size}-", "-", "-0", "0-1,3-4"]:
            with self.subTest(fragment=fragment):
                result, piece = self.request(
                    "GET", url, headers={"Range": "bytes=" + fragment}, expected=416
                )
                self.assertEqual(result["Content-Range"], f"bytes */{size}")
                self.assertEqual(piece, b"")
        self.request("HEAD", "/api/file?id=999", expected=404)

    def test_only_named_downloads(self):
        url = self.render()
        for suffix, name in [
            ("&file=lesson.zip", "lesson.zip"),
            ("&download=1", "lesson.wav"),
            ("&file=clips%2F001.wav&download=1", "clips-001.wav"),
        ]:
            with self.subTest(name=name):
                headers, _ = self.request("HEAD", url + suffix)
                self.assertEqual(headers.get_content_disposition(), "attachment")
                self.assertRegex(headers.get_filename(), r"^listening-[0-9]+-[a-z0-9-]+\.[a-z]+$")
                self.assertTrue(headers.get_filename().endswith("-" + name))
        for name in [
            "../lesson.wav",
            "clips%2F..%2Flesson.wav",
            "lesson.wav%0D%0A",
            "roles/99.wav",
        ]:
            self.request("GET", url + "&file=" + name, expected=404)
        self.request("GET", url + "&id=1", expected=400)
        self.request("GET", "/api/file?id=abc", expected=400)

    def test_cancellation_while_worker_is_running(self):
        started, resume = Event(), Event()
        self.addCleanup(resume.set)

        def synth(*_):
            started.set()
            resume.wait(5)
            return PCM

        self.synth.side_effect = synth
        items = [reference(item) for item in self.get()["lessons"][:2]]
        active, pending = self.post("render", {"items": items}, 202)["ids"]
        self.assertTrue(started.wait(3))
        self.post("cancel", {"id": pending})
        self.post("cancel", {"id": active})
        resume.set()
        for job in (active, pending):
            self.wait_for(job, "cancelled")
            self.request("GET", f"/api/file?id={job}", expected=404)
            self.post("cancel", {"id": job}, 409)

    def test_loopback_host_origin_and_post_guards(self):
        for headers in [
            {"Host": "other.invalid"},
            {"Origin": "https://other.invalid"},
            {"Sec-Fetch-Site": "cross-site", "Sec-Fetch-Mode": "navigate"},
        ]:
            with self.subTest(headers=headers):
                self.request("GET", "/api/view", headers=headers, expected=403)
                self.request(
                    "POST",
                    "/api/import",
                    headers={**POST_HEADERS, **headers},
                    body="{}",
                    expected=403,
                )
        self.request("HEAD", "/api/view", headers={"Host": f"localhost:{self.port}"})
        for headers in [
            {},
            {"Content-Type": "application/json"},
            {"X-Listening": "1", "Content-Type": "text/plain"},
        ]:
            self.request("POST", "/api/import", headers=headers, body="{}", expected=403)
        for length, status in [("0", 413), (str(MAX_BODY + 1), 413), ("-2", 400)]:
            self.request(
                "POST",
                "/api/import",
                headers={**POST_HEADERS, "Content-Length": length},
                body=b"",
                expected=status,
            )
        for invalid in [b"[]", b"{", b'{"a":1,"a":2}', b'{"a":NaN}', b'{"a":"\xff"}']:
            self.request("POST", "/api/import", headers=POST_HEADERS, body=invalid, expected=400)
        self.assertEqual(len(self.get()["lessons"]), 8)
