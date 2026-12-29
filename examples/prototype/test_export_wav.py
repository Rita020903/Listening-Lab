"""无需实际调用语音引擎的单元测试。"""

import json
import tempfile
import unittest
import wave
from pathlib import Path
from unittest.mock import patch

import export_wav as app


class VoiceExportTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.source = Path(temporary.name) / "lesson.json"
        self.output = self.source.with_suffix(".wav")
        self.save([{"speaker": speaker, "text": line} for speaker, line in
                   [("Jo", "Look up!"), ("Kai", "Where?"), ("Jo", "In the oak tree.")]])

    def save(self, lines):
        self.source.write_text(json.dumps({"lines": lines}), encoding="utf-8")

    @patch.object(app, "select_voices", return_value=("First", "Second"))
    @patch.object(app, "render_line", return_value=b"\x12\x34" * 50)
    def test_voice_order_and_gaps(self, render, _):
        app.export(self.source, self.output, gap_ms=40)
        self.assertEqual([call.args[-1] for call in render.call_args_list],
                         ["First", "Second", "First"])
        with wave.open(str(self.output), "rb") as wav:
            self.assertEqual(wav.getparams()[:3], (1, 2, app.RATE))
            self.assertEqual(wav.getnframes(), 3 * 50 + 2 * 882)
            self.assertEqual(wav.readframes(932), b"\x12\x34" * 50 + b"\x00\x00" * 882)

    def test_invalid_input(self):
        for lines in ([], None, ["hi"], [{"speaker": "a", "text": ""}],
                      [{"speaker": "a", "text": "[[slnc 500]]"}],
                      [{"speaker": "a", "text": "bad\ninput"}],
                      [{"speaker": "a", "text": "a"*1501}],
                      [{"speaker": "a", "text": "hello"}]*101):
            self.save(lines)
            with self.assertRaises(ValueError):
                app.read_lines(self.source)

    def test_existing_output(self):
        self.output.write_bytes(b"keep")
        with self.assertRaises(FileExistsError):
            app.export(self.source, self.output)
        self.assertEqual(self.output.read_bytes(), b"keep")

    @patch.object(app, "select_voices", return_value=("First", "Second"))
    @patch.object(app, "render_line", side_effect=[b"\x12\x34", ValueError("test")])
    def test_no_partial_output(self, *_):
        with self.assertRaises(ValueError):
            app.export(self.source, self.output)
        self.assertEqual(list(self.output.parent.iterdir()), [self.source])

    @patch.object(app.os, "access", return_value=True)
    @patch.object(app, "run", return_value="Daniel   en_GB    # Example\nSamantha   en_US    # Hi\n")
    def test_local_voice_list(self, *_):
        self.assertEqual(app.select_voices(None, "Daniel"), ("Samantha", "Daniel"))
        with self.assertRaises(ValueError):
            app.select_voices("-o", None)


if __name__ == "__main__":
    unittest.main()
