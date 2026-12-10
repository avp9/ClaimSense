"""Exact facts, calculated in code from structured fields. No model, no free text."""

TOTAL_LOSS_PERCENT = 75  # repair at or above this share of vehicle value (from the walkthrough)


def calculate(claim: dict, policy: dict, missing: list[str]) -> dict:
    cover = policy["policy"]
    estimate = claim["RepairEstimate"]
    value = cover["vehicle_value"]["amount_minor"]
    repair = None if estimate is None else estimate["amount_minor"]
    known = repair is not None and value > 0
    return {
        "in_force_on_incident_date": policy["in_force_on_incident_date"],
        "not_in_force_reason": policy["not_in_force_reason"],
        # The claim records the claimant, not who was driving.
        "claimant_is_listed_driver": claim["ClaimantToken"] in cover["listed_driver_tokens"],
        "repair_percent_of_value": repair * 100 // value if known else None,
        "possible_total_loss": repair * 100 >= value * TOTAL_LOSS_PERCENT if known else None,
        "missing_documents": missing,
    }
