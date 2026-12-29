"""Check the cooperative queue and the JS audio boundary without network access."""

from contextlib import ExitStack
from io import BytesIO
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch
import wave
from zipfile import ZipFile

from demo.adapter import make_store
from listening import tts


def voice_result():
    data = BytesIO()
    with wave.open(data, "wb") as wav:
        wav.setparams((1, 2, 22050, 0, "NONE", ""))
        wav.writeframes(b"\x22\x10\x88\xea" * 1200)
    return SimpleNamespace(to_py=data.getvalue)


class BrowserQueueTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.speech = Mock(return_value=voice_result())
        stack = ExitStack()
        self.addCleanup(stack.close)
        stack.enter_context(patch.dict(sys.modules, {"js": SimpleNamespace(listeningWav=self.speech)}))
        voices = tts._espeak_voices("1 en-us\n2 en\n")
        stack.enter_context(patch.object(tts, "_backend", return_value=tts._Backend("meSpeak", "", voices)))
        self.db = make_store(Path(self.temp.name))
        self.addCleanup(self.db.close)
        self.lesson = self.db.view()["lessons"][0]

    def test_queue_and_export_without_os_threads(self):
        self.assertIsNone(self.db.thread)
        key = self.db.render({"items": [self.lesson]})["ids"][0]
        self.assertEqual(self.db.jobs()[0]["status"], "working")
        finished = self.db.jobs()[0]
        self.assertEqual(finished["status"], "ready")
        self.assertEqual(finished["done"], len(self.lesson["lines"]))
        self.assertEqual(self.speech.call_count, len(self.lesson["lines"]))
        self.assertGreater(len({call.args[1] for call in self.speech.call_args_list}), 1)
        with ZipFile(self.db.file({"id": key, "file": "lesson.zip"})) as files:
            self.assertIsNone(files.testzip())
            self.assertTrue({"lesson.wav", "manifest.json", "roles/01.wav",
                             "roles/02.wav", "captions.srt"}.issubset(files.namelist()))

    def test_cancel_and_retry(self):
        key = self.db.render({"items": [self.lesson]})["ids"][0]
        self.db.jobs()
        self.db.cancel({"id": key})
        self.assertEqual(self.db.jobs()[0]["status"], "cancelled")
        self.assertFalse(list(self.db.media.iterdir()))
        self.speech.return_value = None
        self.db.render({"items": [self.lesson]})
        failed = self.db.jobs()[0]
        self.assertEqual(failed["status"], "failed")
        self.assertIn("浏览器语音引擎", failed["error"])
        self.assertFalse(list(self.db.media.iterdir()))

