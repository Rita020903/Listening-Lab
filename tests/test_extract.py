"""Regression cases for mixed textbook pages, speech boundaries and correction."""

from copy import deepcopy
import unittest

from listening.extract import classify, clean_lines, examples, parse


def named(text, speaker="Mia"):
    return {"speaker": speaker, "text": text}


class ExampleTests(unittest.TestCase):
    def setUp(self):
        self.books = examples()
        self.rows = [parse(**book) for book in self.books]

    def test_all_three_formats(self):
        self.assertEqual(
            [book["edition"] for book in self.books], ["Harbor 7", "Meadow 7", "Orbit 8"]
        )
        self.assertEqual(list(map(len, self.rows)), [3, 3, 3])
        self.assertEqual(self.rows[0][1], self.rows[0][2])
        unique = self.rows[0][:2] + self.rows[1] + self.rows[2]
        self.assertEqual(sum(len(row["lines"]) for row in unique), 30)
        self.assertEqual(
            [row["kind"] for row in unique],
            [
                "dialogue",
                "dialogue",
                "dialogue",
                "monologue",
                "dialogue",
                "dialogue",
                "unknown",
                "mixed",
            ],
        )
        self.assertEqual(sum(bool(row["issues"]) for row in unique), 1)

    def test_same_title_is_not_a_duplicate(self):
        one, two = self.rows[0][0], self.rows[1][0]
        self.assertEqual((one["title"], two["title"]), ("At the library",) * 2)
        self.assertEqual((one["unit"], two["unit"]), ("Unit 2", "Lesson 3"))
        self.assertEqual(one["lines"][0], named("Where shall we meet after class?"))
        self.assertEqual(two["lines"][0], named("Can I borrow this guide to garden birds?", "Jo"))

    def test_only_speech_selected(self):
        for demo, items in zip(self.books, self.rows):
            for item in items:
                self.assertIn(item["source"], demo["raw"])
                self.assertTrue(item["ignored"])
                for row in item["lines"]:
                    self.assertNotRegex(
                        row["text"], r"Track |Page |Listen and|[\u4e00-\u9fff]|Answer|Questions"
                    )
                if not item["issues"]:
                    self.assertEqual(clean_lines(item["lines"]), item["lines"])
        self.assertIn("Page 14", self.rows[0][0]["ignored"])
        self.assertNotIn("Unit 3", self.rows[0][0]["source"])
        self.assertEqual(
            self.rows[0][0]["lines"][1]["text"],
            "Let’s meet at the library. The art room is closed today.",
        )

    def test_distinct_speakers_and_empty_script(self):
        self.assertEqual(
            [r["speaker"] for r in self.rows[1][2]["lines"]], ["Lina", "Ben", "Kim", "Lina", "Kim"]
        )
        self.assertEqual(
            [r["speaker"] for r in self.rows[2][2]["lines"]],
            ["Narrator", "Nora", "Finn", "Nora", "Narrator"],
        )
        missing = self.rows[2][1]
        self.assertEqual(
            (missing["unit"], missing["title"], missing["lines"]),
            ("Module 2", "The missing notebook", []),
        )
        self.assertIn("空", missing["issues"][0])

    def test_fresh_copies(self):
        self.books[0]["raw"] = "replaced"
        self.rows[0][0]["lines"].clear()
        self.assertEqual(len(parse(**examples()[0])[0]["lines"]), 5)


class Boundaries(unittest.TestCase):
    def section(self, body):
        [one] = parse("Test", "Unit 8 | Night train\n[Listening]\n" + body)
        return one

    def test_lines_and_page_numbers(self):
        fragment = "## module 9： The trip\r\n【听力原文】\r\n第 7 页\r\nJo： Are you ready?\r\n"
        [one] = parse("X", "\ufeff" + fragment)
        self.assertEqual(one["source"], fragment.rstrip())
        self.assertEqual(one["lines"], [named("Are you ready?", "Jo")])
        self.assertEqual(one["unit"], "Module 9")

    def test_unlabelled_line_requires_review(self):
        item = self.section("Kim: Hi!\nWhat time is it?\nLina: It's five.\n")
        self.assertEqual(item["lines"], [named("Hi!", "Kim"), named("It's five.", "Lina")])
        self.assertIn("第 4 行", item["issues"][0])
        self.assertIn("What time is it?", item["source"])

    def test_monologue_is_explicit(self):
        [one] = parse(
            "X",
            "Lesson 4 — Times\n[Monologue]\nOur train leaves at 8:30.\nMeet me at six.\n[Questions]\nWhere?",
        )
        self.assertEqual(one["kind"], "monologue")
        self.assertFalse(one["issues"])
        self.assertEqual(
            one["lines"],
            [named("Our train leaves at 8:30.", "Narrator"), named("Meet me at six.", "Narrator")],
        )

    def test_ambiguous_monologue_can_be_restored_in_source_order(self):
        raw = ("Unit 8 | Park\n[Monologue]\nWe are here in the forest.\n"
               "Listen to the birds.\nListen for the owl.\nThey sing at dawn.\n"
               "[Questions]\nListen to the recording again.")
        [one] = parse("A", raw)
        self.assertEqual(one["source"], raw)
        self.assertTrue(one["issues"])
        self.assertEqual(one["review_lines"], [
            dict(number=4, position=1, speaker="Narrator", text="Listen to the birds."),
            dict(number=5, position=1, speaker="Narrator", text="Listen for the owl."),
        ])
        self.assertEqual(len(one["lines"]), 2)
        self.assertIn("Listen to the recording again.", one["ignored"])

    def test_instructions_stay_out_and_initials_are_speakers(self):
        row = self.section("Listen and choose the time.\nA. Smith: Five o'clock.\n"
                           "Mia: Listen to the birds.\nA. Two hours.\nB. Three hours.")
        self.assertEqual(row["lines"], [named("Five o'clock.", "A. Smith"), named("Listen to the birds.")])
        self.assertEqual(len(row["ignored"]), 3)
        self.assertFalse(row["issues"])
        self.assertFalse(row["review_lines"])

    def test_unsafe_line_cannot_be_restored_by_shortcut(self):
        [one] = parse("A", "Unit 1 | Park\n[Monologue]\nListen to [[rate 0]] this.\nBirds sing.")
        self.assertFalse(one["review_lines"])
        self.assertTrue(one["issues"])

    def test_question_and_answer_do_not_leak(self):
        for marker in (
            "[Questions]",
            "Q1: What time?",
            "Question 1: Who?",
            "Answer key: six",
            "【练习】",
            "Grammar",
        ):
            with self.subTest(marker=marker):
                item = self.section("Mia: We have time.\n" + marker + "\nTeacher: Ignore me.")
                self.assertEqual(item["lines"], [named("We have time.")])
                self.assertIn("Teacher: Ignore me.", item["ignored"])

    def test_more_than_one_recording_marker(self):
        row = self.section("Mia: Wait.\n[Questions]\nWhat did Mia say?\n[Listening]\nLeo: OK.")
        self.assertTrue(row["issues"])
        self.assertEqual(len(row["lines"]), 2)

    def test_unsupported_or_invalid_input(self):
        for book, raw in [
            ("", "x"),
            ("Demo", None),
            ("Demo", "Listening"),
            ("Demo", "Unit 1 - Reading\n[Reading]\nSam: Hello"),
            ("Demo", "Unit 1 | Hello\n[Listening]\nA: Hi\x00"),
            ("Demo", "a" * 300001),
        ]:
            with self.subTest(book=book), self.assertRaises(ValueError):
                parse(book, raw)

    def test_dangerous_or_non_english_line_is_not_synthesizable(self):
        for text in (
            "[[rate 999]] test",
            "［［rate 999］］test",
            "<speak>Hi</speak>",
            "Speak\\here",
            "提示请听",
            "Hello 你好",
            "123",
        ):
            with self.subTest(text=text):
                row = self.section("Mia: " + text)
                self.assertTrue(row["issues"])
                self.assertEqual(row["lines"], [])
                self.assertIn(text, row["source"])


class CorrectionTests(unittest.TestCase):
    def test_spaces_case_and_input_not_mutated(self):
        original = [named("  Ａ\tboat. "), named("Let’s go.", "mia")]
        frozen = deepcopy(original)
        cleaned = clean_lines(original)
        self.assertEqual(cleaned, [named("A boat."), named("Let’s go.")])
        self.assertEqual(original, frozen)
        self.assertEqual(classify(cleaned), "monologue")
        self.assertEqual(classify([]), "unknown")

    def test_payload_limits(self):
        valid = named("Hi")
        for payload in (
            None,
            {},
            [],
            [valid] * 61,
            [{}],
            [None],
            [named("hello", "")],
            [named("hello", "<Mia>")],
            [named("hello", "A" * 41)],
            [named("hello", "Kid " + str(n)) for n in range(11)],
            [named("a" * 451)],
            [named("a" * 401)] * 15,
            [named("a\nb")],
            [named("A\u200bb")],
            [named("Answer: yes")],
        ):
            with self.subTest(type=type(payload)), self.assertRaises(ValueError):
                clean_lines(payload)
        self.assertEqual(len(clean_lines([named("a" * 100)] * 60)), 60)
        self.assertEqual(len(clean_lines([named("a" * 450)])), 1)
