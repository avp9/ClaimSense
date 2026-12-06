# Success Criteria (4, quantified)

Targets are proposed, to be agreed with the approver. Measured on the evaluation suite (20 cases now, 150 by Week 5) and, for latency, on the deployed system.

| # | Criterion | Target | Baseline (today) | How measured |
|---|---|---|---|---|
| 1 | **Decision accuracy** | ≥ 90% of cases match the adjudicated gold outcome (approve / flag / route / deny); 100% of coverage-based decisions cite at least one correct clause ID | Manual first pass: ~85% inter-adjuster agreement (assumed; confirm with client) | Eval suite run in CI; gate fails the build below threshold |
| 2 | **Pipeline latency** | p95 ≤ 60 s from claim submitted to cited draft decision; median ≤ 25 s (vs hours today) | Hours per claim (manual) | Timestamps in audit log; per-node latency in LangSmith traces; dashboard p95 |
| 3 | **Adjuster confirmation rate** | ≥ 85% of co-pilot recommendations confirmed by the adjuster without changing the outcome | Not measured today | Adjuster action recorded per claim: confirmed / overridden |
| 4 | **Fraud routing accuracy** | ≥ 90% recall on seeded fraud cases and ≤ 5% false-route rate on legitimate cases | Score-threshold referral; accuracy unmeasured | Labelled fraud and non-fraud cases in eval suite; confusion matrix |

## Why these numbers
- Accuracy 90% is above the assumed manual consistency, but below a level that would imply the model should not be reviewed. It is a recommendation, not a final decision.
- 60 s p95 meets the "minutes, not hours" requirement with margin for three system reads plus model calls.
- 85% confirmation signals adjusters trust the reasoning. Below that, the co-pilot adds rework.
- Fraud recall is weighted over false routes, but the 5% cap protects SIU capacity.

## Disputes
If a later dispute arises, these numbers, the measurement method, and the eval suite are the settled reference.
