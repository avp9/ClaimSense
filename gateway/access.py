"""Who may see what: the access table (D-026). R is read, W is write, None is no access."""
from common.auth import Principal

AREAS = ("claims", "payments", "pii", "fraud", "policy", "audit")
MATRIX = {
    #                      claims payments pii  fraud policy audit
    "intake":             ("W",   None,    "R", None, None,  "W"),
    "adjuster":           ("W",   "W",     "R", None, "R",   None),
    "fraud_investigator": ("R",   "R",     "R", "W",  "R",   None),
    "customer_service":   ("R",   "R",     "R", "R",  "R",   None),
    "auditor":            ("R",   "R",     "R", "R",  "R",   "R"),
    "agent_service":      ("R",   None,    None, "R", "R",   None),  # the AI pipeline
}
RESTRICTED = "under special review"
POLICY_FACTS = ("in_force_on_incident_date", "not_in_force_reason", "claimant_is_listed_driver",
                "repair_percent_of_value", "possible_total_loss")


def permissions(role: str) -> dict:
    return dict(zip(AREAS, MATRIX[role]))


def can_read(role: str, area: str) -> bool:
    level = permissions(role)[area]
    # "W" on the audit log means a role's actions are written to it, not that it may view it.
    return level == "R" if area == "audit" else level is not None


def redact_claim(principal: Principal, claim: dict) -> dict:
    """Remove what the role may not see from a claim record."""
    claim = {**claim}
    recommendation = claim.get("AgentRecommendedDecision")
    if recommendation and not can_read(principal.role, "policy"):
        claim["AgentRecommendedDecision"] = recommendation = {
            "outcome": recommendation["outcome"], "confidence": recommendation["confidence"],
            "version": recommendation["version"], "restricted": "details need policy access"}
    if not can_read(principal.role, "fraud"):
        # "route" means referred to fraud investigators, so it is itself a fraud flag.
        if recommendation and recommendation["outcome"] == "route":
            claim["AgentRecommendedDecision"] = {"restricted": RESTRICTED}
        claim["AdjusterDecisions"] = [
            {**d, "outcome": RESTRICTED, "reasoning": ""} if d["outcome"] == "route" else d
            for d in claim["AdjusterDecisions"]]
        claim["ClaimHistory"] = [
            {**h, "event": h["event"].replace(": route", f": {RESTRICTED}")}
            for h in claim["ClaimHistory"]]
    return claim


def redact_dossier(principal: Principal, dossier: dict) -> dict:
    result = {**dossier, "claim": redact_claim(principal, dossier["claim"])}
    if not can_read(principal.role, "policy"):
        result.pop("policy")
        result["computed_facts"] = {k: v for k, v in dossier["computed_facts"].items()
                                    if k not in POLICY_FACTS}
    return result
