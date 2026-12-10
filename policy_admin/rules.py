"""Cover in force, worked out from dates only. The policy status field is never consulted."""
from datetime import date


def not_in_force_reason(incident: date, term_start: date, term_end: date,
                        cancelled_on: date | None) -> str | None:
    """None means in force. Term dates are inclusive; cancellation applies from its own day."""
    if cancelled_on is not None and incident >= cancelled_on:
        return "cancelled"
    if incident < term_start:
        return "before_term"
    if incident > term_end:
        return "after_term"
    return None
