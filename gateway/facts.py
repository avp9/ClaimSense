"""Exact facts, calculated in code from structured fields. No model, no free text."""

TOTAL_LOSS_PERCENT = 75  # repair at or above this share of vehicle value (from the walkthrough)


# Kinds that should not exist before the loss. A medical note may legitimately be older.
DATED_AFTER_LOSS = {"police_report", "photo", "repair_estimate"}


def calculate(claim: dict, policy: dict, missing: list[str], documents: list[dict]) -> dict:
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
        "documents_dated_before_incident": [
            d["document_id"] for d in documents
            if d["kind"] in DATED_AFTER_LOSS and d["document_date"]
            and d["document_date"] < claim["IncidentDetails"]["incident_date"]],  # ISO dates
    }
