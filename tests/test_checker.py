import unittest

from app import compare_answers, diagnose_answer, normalize


class AnswerCheckTests(unittest.TestCase):
    def test_normalize_punctuation_and_spacing(self):
        self.assertEqual(normalize("  ¡Hola,   mundo! "), "hola mundo")

    def test_accent_sensitive_by_default(self):
        self.assertNotEqual(normalize("canción"), normalize("cancion"))

    def test_ignore_accents_option(self):
        self.assertEqual(normalize("canción", True), normalize("cancion", True))

    def test_exact_answer_is_correct(self):
        result = compare_answers("Buenos días", "buenos días")
        self.assertEqual(result["status"], "correct")
        self.assertEqual(result["percent"], 100)

    def test_near_match_is_close(self):
        result = compare_answers("Buenos días", "Buenos día")
        self.assertEqual(result["status"], "close")

    def test_diagnosis_finds_missing_word(self):
        message = diagnose_answer("Yo quiero comer", "Yo quiero")
        self.assertIn("Missing word(s): comer", message)

    def test_diagnosis_finds_replaced_word(self):
        message = diagnose_answer("Yo quiero agua", "Yo quiero leche")
        self.assertIn("reference has agua", message)

    def test_empty_reference_is_missing(self):
        self.assertEqual(compare_answers("", "hola")["status"], "missing")


if __name__ == "__main__":
    unittest.main()
