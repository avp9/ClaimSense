"""The gate itself: it must refuse a bad case file and fail when an answer is wrong."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from evals.run import CASES, evaluate, load_cases, report  # noqa: E402


class GateTest(unittest.TestCase):
    def test_a_wrong_answer_fails_the_gate(self):
        cases = load_cases()
        cases[5]["expected_facts"]["in_force_on_incident_date"] = True  # E06 is lapsed
        text, passed = report(cases, evaluate(cases))
        self.assertFalse(passed)
        self.assertIn("E06 facts", text)
        self.assertIn("NOT RUN", text)

    def test_nothing_shown_to_a_model_says_it_is_test_data(self):
        for case in load_cases():
            self.assertNotIn("synthetic", json.dumps(case["input"]).lower(), case["id"])

    def test_a_short_case_file_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            short = Path(tmp) / "cases.jsonl"
            short.write_text("\n".join(CASES.read_text().splitlines()[:19]))
            with self.assertRaises(ValueError):
                load_cases(short)


if __name__ == "__main__":
    unittest.main()
