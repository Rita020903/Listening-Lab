"""Exercise all local speech protocols without needing an installed system voice."""

from pathlib import Path
from tempfile import TemporaryDirectory
import json
import subprocess
import unittest
from unittest.mock import patch
import wave

from listening import tts

PCM = b"\x01\x02\x00\x00" * 50


def write_wav(path, frames=PCM, rate=tts.RATE):
    with wave.open(str(path), "wb") as wav:
        wav.setparams((1, 2, rate, 0, "NONE", "not compressed"))
        wav.writeframes(frames)


def backend(engine, voice):
    return tts._Backend(engine, "executable", (voice,))


class VoiceTests(unittest.TestCase):
    def test_macos_readers_priority_and_locale(self):
        listing = (
            "Daniel    en_GB    # Hello\n"
            "Zarvox     en_US # Hello\n"
            "Brigitte   fr_FR # Bonjour\n"
            "Karen en_AU # Hi\n"
            "Samantha   en_US # Hello\n"
        )
        voices = tts._say_voices(listing)
        self.assertEqual([v.name for v in voices], ["Samantha", "Daniel", "Karen"])
        with patch.object(tts, "_backend", return_value=tts._Backend("say", "say", voices)):
            original = tts.discover()
            self.assertEqual(original["voices"][0]["lang"], "en-US")
            original["voices"].clear()
            self.assertEqual(len(tts.discover()["voices"]), 3)

    def test_absent_native_speech(self):
        with (
            patch.object(tts, "_backend", return_value=tts._Backend("none", "", ())),
            patch.object(tts, "_run") as run,
        ):
            self.assertEqual(tts.discover()["voices"], [])
            with self.assertRaises(ValueError):
                tts.synth("Which bus?", "", 150)
            run.assert_not_called()

    def test_no_arguments_or_control_characters_from_lesson(self):
        voice = tts._Voice("voice", "Reader", "en-US", "reader")
        with (
            patch.object(tts, "_backend", return_value=backend("say", voice)),
            patch.object(tts, "_run") as run,
        ):
            for text in (
                "",
                "!",
                " \n",
                "A\nB",
                "A\tB",
                "Line\x00end",
                "x" * 1501,
                "hello [[rate 0]]",
                "［［voice Example］］",
                "<break/>",
                "x{}",
                "C:\\file",
                None,
            ):
                with self.assertRaises(ValueError, msg=str(text)):
                    tts.synth(text, "voice", 145)
            for value in (99, 211, True, "140", 140.0, None):
                with self.assertRaises(ValueError):
                    tts.synth("Ready?", "voice", value)
            for key in (None, "-v", "not installed", "voice\n"):
                with self.assertRaises(ValueError):
                    tts.synth("Ready?", key, 145)
            run.assert_not_called()

    def test_mac_file_protocol(self):
        voice = tts._Voice("voice", "Reader", "en-US", "reader")
        line = "-v Jane's English book costs $3."

        def run(argv):
            self.assertNotIn(line, argv)
            if argv[0] == "executable":
                self.assertEqual(Path(argv[-1]).read_text(encoding="utf-8"), line)
                self.assertEqual(argv[argv.index("-r") + 1], "100")
            else:
                write_wav(argv[-1])

        with (
            patch.object(tts, "_backend", return_value=backend("say", voice)),
            patch.object(tts, "_run", side_effect=run) as call,
        ):
            self.assertEqual(tts.synth(line, "voice", 100), PCM)
            self.assertEqual(call.call_count, 2)
            self.assertFalse(Path(call.call_args.args[0][-1]).exists())

    def test_espeak_language_detection(self):
        a = tts._espeak_voices(" 5  en-gb  M English\n  5 en-us M EnglishUS\n")
        self.assertEqual(a[0].lang, "en-US")
        self.assertEqual(a[1].lang, "en-GB")
        self.assertEqual(len(set(v.id for v in a)), 4)
        self.assertEqual(tts._espeak_voices("5 de M German\n"), ())
        self.assertTrue(tts._espeak_voices("  5 en M English\n"))

    def test_espeak_pipes_lesson_via_stdin(self):
        line = "Is this the town centre?"
        voice = tts._espeak_voices("5 en M English\n")[0]

        def run(argv, data):
            self.assertEqual(data, line.encode("utf-8"))
            self.assertEqual(argv[-1], "--stdin")
            self.assertNotIn(line, argv)
            write_wav(argv[argv.index("-w") + 1])

        with (
            patch.object(tts, "_backend", return_value=backend("espeak", voice)),
            patch.object(tts, "_run", side_effect=run),
        ):
            self.assertEqual(tts.synth(line, voice.id, 210), PCM)

    def test_windows_json_over_stdin(self):
        voices = tts._windows_voices(
            '[{"name":"Other","lang":"fr-FR"},{"name":"Name","lang":"en-US"}]'
        )
        self.assertEqual(len(voices), 1)
        voice = voices[0]
        line = "Jane’s English book costs $3."

        def run(argv, data):
            self.assertNotIn(line, " ".join(argv))
            self.assertIn("-NonInteractive", argv)
            job = json.loads(data.decode("ascii"))
            self.assertEqual(job["text"], line)
            self.assertEqual(job["voice"], voice.native)
            self.assertIs(type(job["speed"]), int)
            write_wav(job["file"])

        with (
            patch.object(tts, "_backend", return_value=backend("windows", voice)),
            patch.object(tts, "_run", side_effect=run),
        ):
            self.assertEqual(tts.synth(line, voice.id, 140), PCM)

    def test_failure_on_empty_silent_wrong_rate_truncated_or_invalid(self):
        with TemporaryDirectory() as folder:
            name = Path(folder) / "voice.wav"
            for frames, rate in [(b"", 22050), (bytes(80), 22050), (PCM, 44100)]:
                write_wav(name, frames, rate)
                with self.assertRaises(ValueError):
                    tts._read_pcm(name)
            write_wav(name)
            name.write_bytes(name.read_bytes()[:-2])
            with self.assertRaises(ValueError):
                tts._read_pcm(name)
            name.write_bytes(b"not audio")
            with self.assertRaises(ValueError):
                tts._read_pcm(name)

    def test_timeouts_and_missing_program(self):
        for error in (
            FileNotFoundError(),
            subprocess.TimeoutExpired("say", 45),
            subprocess.CalledProcessError(1, "say"),
        ):
            with patch.object(subprocess, "run", side_effect=error) as run:
                with self.assertRaises(ValueError):
                    tts._run(["program"])
                self.assertIs(run.call_args.kwargs["shell"], False)
