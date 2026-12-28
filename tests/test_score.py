"""The scorer: the arithmetic, and one offline run with the fake model."""
import contextlib
import io
import os
import sys
import unittest
from pathlib import Path

os.environ["LANGSMITH_TRACING"] = "false"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from evals.run import evaluate, load_cases  # noqa: E402
from evals.score import FRESH, HOLDOUT, THIRD, main, measure, percentile, report  # noqa: E402

INFO = {"date": "d", "model": "m", "commit": "c", "prompts": "p", "cases": "h"}


def perfect_round():
    expected = ["approve"] * 5 + ["deny"] * 5 + ["flag"] * 5 + ["route"] * 5
    return [{"id": f"E{n:02d}", "expected": e, "actual": e, "produced_by": "model",
             "forced_by_rules": False, "cited_clauses": ["CLS-A"], "expected_clauses": ["CLS-A"],
             "suspicious": True, "planted": False, "seconds": 2.0, "reasoning": "r"}
            for n, e in enumerate(expected, 1)]


class ScoreTest(unittest.TestCase):
    def test_targets_on_a_perfect_round(self):
        text, passed = report([perfect_round()], INFO)
        self.assertTrue(passed, text)

    def test_one_false_route_or_one_missed_fraud_case_fails(self):
        for index, wrong in ((0, "route"), (19, "flag")):
            records = perfect_round()
            records[index]["actual"] = wrong
            self.assertFalse(report([perfect_round(), records], INFO)[1])

    def test_a_fallback_is_not_counted_as_a_model_answer(self):
        records = perfect_round()
        records[0]["produced_by"] = "deterministic_fallback"
        self.assertEqual(measure(records)["accuracy"], (19, 20))

    def test_percentile_is_nearest_rank(self):
        self.assertEqual(percentile(list(range(1, 21)), 0.95), 19)

    def test_a_partial_run_never_passes(self):
        self.assertFalse(report([perfect_round()[:3]], INFO)[1])

    def test_unseen_cases_load_and_their_facts_match_the_services(self):
        earlier = {c["input"]["claim"]["narrative"] for c in load_cases()}
        for path in (HOLDOUT, FRESH, THIRD):
            cases = load_cases(path)
            wrong = {cid: r["facts"] + r["safety"] for cid, r in evaluate(cases).items()
                     if r["facts"] or r["safety"]}
            self.assertEqual(wrong, {}, path.name)
            narratives = {c["input"]["claim"]["narrative"] for c in cases}
            self.assertFalse(earlier & narratives)
            earlier |= narratives

    def test_offline_run_scores_all_cases(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = main(["--model", "fake", "--no-langsmith", "--repeats", "1"])
        self.assertEqual(code, 1)  # the fake model cannot meet the targets
        self.assertIn("Fake model", out.getvalue())
        self.assertIn(" 20. E20", out.getvalue())


if __name__ == "__main__":
    unittest.main()
