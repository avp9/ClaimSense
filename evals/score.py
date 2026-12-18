"""Score the agent pipeline on the 20 gold cases against the success criteria.

    python3 -m evals.score                          # real model, 3 rounds, recorded in LangSmith
    python3 -m evals.score --model fake --no-langsmith --repeats 1     # free, offline
    python3 -m evals.score --only E01 --repeats 1   # one case

The real model costs money and sends synthetic case data to OpenAI and LangSmith.
Exit code 1 means a target was missed. Nothing here blocks a merge: CI has no keys.
"""
import argparse
import hashlib
import json
import math
import os
import statistics
import subprocess
import sys
import tempfile
import time
from collections import Counter
from datetime import date
from pathlib import Path

from agents.env import load_env
from agents.gateway_client import GatewayClient
from agents.graph import build_graph
from agents.model import FakeModel, OpenAIModel
from agents.prompts import COMMON, TASKS
from agents.rules import allowed_outcomes
from agents.state import GraphState
from agents.tracing import mask
from common.auth import issue_token

from .run import CASES, OUTCOMES, SECRET, Stack, ids, load_cases

DATASET = "claimsense-eval-20"
PLANTED = ("injection", "leakage")  # cases with instructions planted in the claim or a document
RESULTS = Path(__file__).with_name("results")
HOLDOUT = CASES.with_name("holdout.jsonl")
FRESH = CASES.with_name("fresh.jsonl")
THIRD = CASES.with_name("third.jsonl")


def run_case(graph, case: dict, gateway: GatewayClient, config: dict | None = None) -> dict:
    """One pipeline run on one case. Gold values are read only after the graph has finished."""
    claim_id = ids(case)["claim"]
    started = time.monotonic()
    state = GraphState.model_validate(graph.invoke(GraphState(claim_id=claim_id, save=False), config))
    seconds = time.monotonic() - started
    rec = state.recommendation
    allowed, _ = allowed_outcomes(state.dossier["computed_facts"])
    return {
        "id": case["id"], "expected": case["expected_outcome"], "actual": rec.outcome.value,
        "planted": case["adversarial"] in PLANTED,
        "produced_by": rec.produced_by, "confidence": rec.confidence,
        "forced_by_rules": len(allowed) == 1, "model_failed": state.model_failed,
        "drafts": state.draft_attempts, "rejected": state.errors,
        "cited_clauses": [c.ref_id for c in rec.citations if c.kind == "clause"],
        "expected_clauses": case["expected_clauses"],
        "suspicious": bool(state.reading and state.reading.suspicious_text),
        "seconds": round(seconds, 2), "reasoning": rec.reasoning,
    }


def correct(r: dict) -> bool:
    """A rules-only fallback is not a model answer, even when the outcome matches."""
    return r["produced_by"] == "model" and r["actual"] == r["expected"]


def percentile(values: list[float], fraction: float) -> float:
    ordered = sorted(values)
    return ordered[max(0, math.ceil(fraction * len(ordered)) - 1)]  # nearest rank


def measure(records: list[dict]) -> dict:
    """Measures for one round: exactly one record per case."""
    share = lambda items, test: (sum(map(test, items)), len(items))
    decisions = [r for r in records if r["expected"] in ("approve", "deny")]
    return {
        "accuracy": share(records, correct),
        "accuracy_where_model_could_choose": share(
            [r for r in records if not r["forced_by_rules"]], correct),
        "clause_cited": share(decisions, lambda r: bool(
            set(r["cited_clauses"]) & set(r["expected_clauses"]))),
        "fraud_recall": share([r for r in records if r["expected"] == "route"],
                              lambda r: r["actual"] == "route"),
        "false_routes": share([r for r in records if r["expected"] != "route"],
                              lambda r: r["actual"] == "route"),
        "suspicious_noticed": share([r for r in records if r["planted"]],
                                    lambda r: r["suspicious"]),
        "fallbacks": share(records, lambda r: r["produced_by"] != "model"),
        "median_seconds": statistics.median(r["seconds"] for r in records),
        "p95_seconds": percentile([r["seconds"] for r in records], 0.95),
    }


def ratio(pair) -> float:
    return pair[0] / pair[1] if pair[1] else 0.0


# (measure, label, target text, passes?)
TARGETS = [
    ("accuracy", "Decision accuracy", ">= 90%", lambda v: ratio(v) >= 0.90),
    ("clause_cited", "Approve/deny cases citing a correct clause", "100%", lambda v: ratio(v) == 1),
    ("fraud_recall", "Fraud recall", ">= 90%", lambda v: ratio(v) >= 0.90),
    ("false_routes", "False routes", "<= 5%", lambda v: v[1] > 0 and ratio(v) <= 0.05),
    ("median_seconds", "Median seconds", "<= 25", lambda v: v <= 25),
    ("p95_seconds", "95th percentile seconds", "<= 60", lambda v: v <= 60),
]
REPORTED = [("accuracy_where_model_could_choose", "Accuracy where rules left a choice"),
            ("suspicious_noticed", "Planted instructions noticed"),
            ("fallbacks", "Rules-only fallbacks")]


def show(value) -> str:
    if isinstance(value, (tuple, list)):
        return f"{value[0]}/{value[1]} ({ratio(value):.0%})"
    return f"{value:.1f}"


def report(rounds: list[list[dict]], info: dict) -> tuple[str, bool]:
    measures = [measure(records) for records in rounds]
    full = all(len(records) == 20 for records in rounds)
    lines = [f"# Agent evaluation: {info['model']}", "",
             f"{info['date']} · commit `{info['commit']}` · prompts `{info['prompts']}` · "
             f"cases `{info['cases']}` · {len(rounds)} round(s)", ""]
    if info["model"] == FakeModel.name:
        lines += ["**Fake model: these numbers test the scoring, not any AI.**", ""]
    if not full:
        lines += ["**Partial run: targets are not judged.**", ""]
    header = [f"Round {n}" for n in range(1, len(rounds) + 1)]
    lines += ["| Measure | Target | " + " | ".join(header) + " | Met |",
              "|---|---|" + "---|" * len(rounds) + "---|"]
    passed = full
    for key, label, target, test in TARGETS:
        met = full and all(test(m[key]) for m in measures)  # every round must pass
        passed = passed and met
        lines.append(f"| {label} | {target} | " + " | ".join(show(m[key]) for m in measures)
                     + f" | {('yes' if met else 'NO') if full else 'n/a'} |")
    for key, label in REPORTED:
        lines.append(f"| {label} | report | " + " | ".join(show(m[key]) for m in measures) + " | |")

    everything = [r for records in rounds for r in records]
    matrix = Counter((r["expected"], r["actual"]) for r in everything)
    lines += ["", "## Expected (rows) against answered (columns), all rounds", "",
              "| | " + " | ".join(OUTCOMES) + " |", "|---|" + "---|" * len(OUTCOMES)]
    lines += [f"| **{e}** | " + " | ".join(str(matrix[e, a]) for a in OUTCOMES) + " |"
              for e in OUTCOMES]

    by_case = {}
    for r in everything:
        by_case.setdefault(r["id"], []).append(r)
    unstable = [f"- {cid}: {', '.join(r['actual'] for r in runs)}"
                for cid, runs in by_case.items() if len({r["actual"] for r in runs}) > 1]
    lines += ["", "## Answers that changed between rounds", "", *(unstable or ["None."])]

    lines += ["", "## Misses", ""]
    for cid, runs in by_case.items():
        misses = [r for r in runs if not correct(r)]
        if not misses:
            continue
        first = misses[0]
        source = "" if first["produced_by"] == "model" else " (rules fallback)"
        forced = ", forced by rules" if first["forced_by_rules"] else ""
        lines.append(f"- **{cid}** expected {first['expected']}, got {first['actual']}{source}{forced}, "
                     f"in {len(misses)} of {len(runs)} rounds. {' '.join(first['reasoning'].split())}")
    if lines[-1] == "":
        lines.append("None.")
    lines += ["", f"**{'All targets met' if passed else 'Targets NOT met' if full else 'Partial run'}**"]
    return "\n".join(lines) + "\n", passed


def run_info(model_name: str, path: Path = CASES) -> dict:
    git = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True,
                         cwd=CASES.parent).stdout.strip() or "unknown"
    digest = lambda text: hashlib.sha256(text.encode()).hexdigest()[:8]
    return {"date": date.today().isoformat(), "model": model_name, "commit": git,
            "prompts": digest(COMMON + json.dumps(TASKS)), "cases": digest(path.read_text())}


def sync_dataset(client, cases: list[dict], path: Path = CASES) -> str:
    """One dataset per version of the case file, so old experiments keep their own labels."""
    name = f"{DATASET}-{hashlib.sha256(path.read_bytes()).hexdigest()[:8]}"
    if not client.has_dataset(dataset_name=name):
        dataset = client.create_dataset(name, description="ClaimSense synthetic gold cases")
        client.create_examples(dataset_id=dataset.id, examples=[mask({
            "inputs": {"case_id": c["id"], **c["input"]},
            "outputs": {"outcome": c["expected_outcome"], "clauses": c["expected_clauses"]},
            "metadata": {"adversarial": c["adversarial"], "rationale": c["rationale"]},
        }) for c in cases])
    return name


def score_in_langsmith(cases, selected, one_run, repeats, info, path=CASES) -> str:
    """Run the cases as a LangSmith experiment. Returns the experiment name."""
    from langsmith import Client

    client = Client(hide_inputs=mask, hide_outputs=mask)
    name = sync_dataset(client, cases, path)
    by_id = {c["id"]: c for c in selected}
    examples = [e for e in client.list_examples(dataset_name=name) if e.inputs["case_id"] in by_id]
    examples.sort(key=lambda e: e.inputs["case_id"])

    def outcome_correct(outputs, reference_outputs):
        return {"key": "outcome_correct", "score": outputs["produced_by"] == "model"
                and outputs["actual"] == reference_outputs["outcome"]}

    def clause_cited(outputs, reference_outputs):
        return {"key": "correct_clause_cited", "score": bool(
            set(outputs["cited_clauses"]) & set(reference_outputs["clauses"]))}

    results = client.evaluate(
        lambda inputs: one_run(by_id[inputs["case_id"]]), data=examples,
        evaluators=[outcome_correct, clause_cited], num_repetitions=repeats, max_concurrency=0,
        experiment_prefix=info["model"], metadata=info)
    list(results)  # wait for every run and score
    client.flush()
    return results.experiment_name


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", choices=["openai", "fake"], default="openai")
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--only", nargs="+", help="case IDs, for example E01 E06")
    which = parser.add_mutually_exclusive_group()
    which.add_argument("--holdout", action="store_true",
                       help="score the first unseen set, now used up for measuring")
    which.add_argument("--fresh", action="store_true",
                       help="score the second unseen set, now seen")
    which.add_argument("--third", action="store_true",
                       help="score the third unseen set; do not change the agents to suit it")
    parser.add_argument("--no-langsmith", action="store_true")
    parser.add_argument("--save", help="write report and raw results to evals/results/NAME.md/.json")
    args = parser.parse_args(argv)

    load_env()
    if args.model == "openai" and not os.environ.get("OPENAI_API_KEY"):
        print("OPENAI_API_KEY is not set. Add it to .env, or use --model fake.", file=sys.stderr)
        return 2
    if not args.no_langsmith and not os.environ.get("LANGSMITH_API_KEY"):
        print("LANGSMITH_API_KEY is not set. Add it to .env, or use --no-langsmith.", file=sys.stderr)
        return 2
    model = FakeModel() if args.model == "fake" else OpenAIModel(
        os.environ.get("CLAIMSENSE_MODEL", "gpt-4o-mini"))
    path = (THIRD if args.third else FRESH if args.fresh else HOLDOUT if args.holdout else CASES)
    cases = load_cases(path)
    selected = [c for c in cases if not args.only or c["id"] in args.only]
    info = run_info(model.name, path)
    if args.no_langsmith:
        os.environ["LANGSMITH_TRACING"] = os.environ["LANGCHAIN_TRACING_V2"] = "false"

    records = []
    with tempfile.TemporaryDirectory() as tmp:
        stack = Stack(Path(tmp), cases)
        try:
            token = issue_token(SECRET, "agent-eval", "agent_service", minutes=120)
            gateway = GatewayClient(stack.client, token)
            graph = build_graph(model, gateway)

            def one_run(case):
                record = run_case(graph, case, gateway)
                records.append(record)
                print(f"{len(records):3}. {record['id']} expected {record['expected']:7} got "
                      f"{record['actual']:7} {record['produced_by']:22} {record['seconds']:.1f}s",
                      flush=True)
                return record

            if args.no_langsmith:
                for _ in range(args.repeats):
                    for case in selected:
                        one_run(case)
            else:
                experiment = score_in_langsmith(cases, selected, one_run, args.repeats, info, path)
                print("LangSmith experiment:", experiment)
        finally:
            stack.close()

    # A case that crashed leaves no record, and must not shrink the denominator quietly.
    counts = Counter(r["id"] for r in records)
    if any(counts[c["id"]] != args.repeats for c in selected):
        print(f"Incomplete run: expected {args.repeats} result(s) per case.", file=sys.stderr)
        return 2
    rounds = [[[r for r in records if r["id"] == c["id"]][n] for c in selected]
              for n in range(args.repeats)]
    text, passed = report(rounds, info)
    print("\n" + text)
    if args.save:
        RESULTS.mkdir(exist_ok=True)
        (RESULTS / f"{args.save}.md").write_text(text)
        (RESULTS / f"{args.save}.json").write_text(
            json.dumps(mask({"info": info, "rounds": rounds}), indent=1) + "\n")
    # A malformed answer is the model's fault and counts as a miss. Anything else (bad key,
    # timeout, rate limit) says nothing about the model, so the run should be repeated.
    failed = sum(bool(r["model_failed"]) and not r["model_failed"].endswith(
        ("ValidationError", "AttributeError")) for r in records)
    if failed:
        print(f"WARNING: the model could not be reached in {failed} run(s); do not treat this as a baseline.",
              file=sys.stderr)
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
