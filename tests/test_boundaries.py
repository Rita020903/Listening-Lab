"""Exercise ambiguous speech and classroom directions in original, synthetic scripts."""

from unittest import TestCase

from listening import extract, material


def preview(body, mode="Monologue"):
    [item] = extract.parse("Sample", f"Unit 8 | Park\n[{mode}]\n{body}")
    return material.dedup([], [dict(item, edition="Sample")])[0]


class SpeechChecks(TestCase):
    def test_ordinary_narration(self):
        item = preview("We are here in the forest.\nBirds are singing.\nThey sing at dawn.")
        self.assertEqual((len(item["lines"]), item["label"]), (3, "new"))

    def test_ambiguous_imperative_is_recoverable(self):
        item = preview("We are here in the forest.\nListen to the birds.\nThey sing at dawn.")
        self.assertEqual(item["label"], "check")
        [candidate] = item["review_lines"]
        self.assertEqual((candidate["number"], candidate["position"], candidate["text"]),
                         (4, 1, "Listen to the birds."))

    def test_initial_imperative_with_no_other_lines(self):
        item = preview("Listen again.")
        self.assertEqual((item["label"], item["lines"]), ("check", []))
        self.assertEqual(item["review_lines"][0]["position"], 0)

    def test_repeat_in_separate_positions(self):
        item = preview("Listen for the owl.\nCan you hear it?\nListen for the owl.")
        self.assertEqual([c["position"] for c in item["review_lines"]], [0, 1])

    def test_explicit_narrator_is_speech(self):
        item = preview("Narrator: Listen to the birds.")
        self.assertEqual((item["label"], item["lines"][0]["text"]), ("new", "Listen to the birds."))

    def test_explicit_instruction_stays_out(self):
        item = preview("Directions: Listen to the recording.\nThe park is open.")
        self.assertEqual((item["label"], len(item["lines"]), len(item["ignored"])), ("new", 1, 1))

    def test_classroom_prompt_before_dialogue(self):
        item = preview("Listen and choose an answer.\nAlex: Listen to the birds.", "Listening")
        self.assertEqual(item["lines"], [{"speaker": "Alex", "text": "Listen to the birds."}])
        self.assertEqual(item["ignored"], ["Listen and choose an answer."])

    def test_question_block_never_offers_restore(self):
        item = preview("It is dawn.\n[Questions]\nListen again.\nA. Smith: Five o'clock.")
        self.assertEqual((item["review_lines"], len(item["lines"]), len(item["ignored"])), ([], 1, 3))
