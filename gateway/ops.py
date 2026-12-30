"""Monitoring: request and review figures, and the alarms raised from them (D-028).

The page and the alarms hold totals only, never claim or personal data.
"""
import asyncio
import logging
import math
import os
import statistics
import threading
from datetime import timedelta

import httpx
from fastapi import Depends, FastAPI, Request
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import delete, select

from common.auth import Principal, audit, current_principal, forbid
from common.db import utcnow
from common.web import log_event

from . import upstream
from .access import can_read
from .db import AlarmRow, RequestRow, ReviewRow

SERVICES = {"claims": "ClaimsManagement", "documents": "DocumentStore", "policy": "Policy service"}
CHECK_SECONDS = float(os.environ.get("CLAIMSENSE_ALARM_SECONDS", "30"))
WINDOW = timedelta(minutes=5)          # "recent" requests
KEEP = timedelta(days=7)
MIN_REQUESTS, MAX_ERROR_RATE = 5, 0.05
SLOW_P95_MS, SLOW_MEDIAN_MS = 60_000, 25_000  # success criterion 2
MIN_REVIEWS, MAX_FALLBACK_RATE = 3, 0.20
CONFIRMATION_TARGET = 0.85             # success criterion 3


class ReviewReport(BaseModel):
    model_config = ConfigDict(extra="forbid")
    run_id: str = Field(pattern=r"^[0-9a-f-]{36}$")
    claim_id: str = Field(pattern=r"^CLM-\d{4}-\d{4}$")
    model: str = Field(min_length=1, max_length=64)
    duration_ms: int = Field(ge=0, le=3_600_000)
    input_tokens: int = Field(ge=0)
    output_tokens: int = Field(ge=0)
    redrafts: int = Field(ge=0, le=10)
    fallback: bool


def percentile(values: list[int], share: float) -> int | None:
    """Nearest rank: a value that was really measured."""
    return sorted(values)[math.ceil(share * len(values)) - 1] if values else None


def probe(app: FastAPI) -> dict[str, bool]:
    up = {}
    for name in SERVICES:
        try:
            up[name] = app.state.upstreams[name].get("/health", timeout=3).status_code == 200
        except httpx.HTTPError:
            up[name] = False
    return up


def figures(app: FastAPI) -> dict:
    with app.state.sessions() as session:
        requests = session.scalars(select(RequestRow)
                                   .where(RequestRow.at >= utcnow() - WINDOW)).all()
        reviews = session.scalars(select(ReviewRow)
                                  .order_by(ReviewRow.at.desc()).limit(20)).all()
    errors = sum(r.status >= 500 for r in requests)
    times = [r.duration_ms for r in requests]
    review_times = [r.duration_ms for r in reviews]
    latest = reviews[:10]
    return {
        "requests": {"minutes": int(WINDOW.total_seconds() // 60), "count": len(requests),
                     "server_errors": errors,
                     "error_rate": errors / len(requests) if requests else None,
                     "median_ms": percentile(times, 0.5), "p95_ms": percentile(times, 0.95)},
        "reviews": {"count": len(reviews),
                    "median_ms": int(statistics.median(review_times)) if review_times else None,
                    "p95_ms": percentile(review_times, 0.95),
                    "input_tokens": sum(r.input_tokens for r in reviews),
                    "output_tokens": sum(r.output_tokens for r in reviews),
                    "redrafts": sum(r.redrafts for r in reviews),
                    "fallbacks": sum(r.fallback for r in reviews),
                    "latest_count": len(latest),
                    "latest_fallback_rate": (sum(r.fallback for r in latest) / len(latest)
                                             if latest else None),
                    "models": sorted({r.model for r in reviews})},
    }


def conditions(up: dict[str, bool], data: dict) -> dict[str, str]:
    """The alarms that should be on right now: name -> what is wrong."""
    on = {f"{name}_down": f"{SERVICES[name]} is not answering." for name, ok in up.items() if not ok}
    requests, reviews = data["requests"], data["reviews"]
    if requests["count"] >= MIN_REQUESTS and requests["error_rate"] > MAX_ERROR_RATE:
        on["errors"] = (f"{requests['server_errors']} of {requests['count']} requests failed in "
                        f"the last {requests['minutes']} minutes.")
    if reviews["count"] >= MIN_REVIEWS and reviews["p95_ms"] > SLOW_P95_MS:
        on["slow_reviews"] = f"AI review p95 is {reviews['p95_ms'] / 1000:.0f} s (limit 60 s)."
    if reviews["latest_count"] >= MIN_REVIEWS and reviews["latest_fallback_rate"] > MAX_FALLBACK_RATE:
        on["ai_fallback"] = (f"{reviews['latest_fallback_rate']:.0%} of the last "
                             f"{reviews['latest_count']} AI reviews fell back to rules.")
    return on


def check(app: FastAPI) -> tuple[dict, dict]:
    """Measure, then raise and clear alarms. One at a time, so an alarm is raised once."""
    with app.state.alarm_lock:
        up, data = probe(app), figures(app)
        on = conditions(up, data)
        with app.state.sessions.begin() as session:
            session.execute(delete(RequestRow).where(RequestRow.at < utcnow() - KEEP))
            active = {a.name: a for a in
                      session.scalars(select(AlarmRow).where(AlarmRow.cleared_at.is_(None)))}
            for name, detail in on.items():
                if name in active:
                    active[name].detail = detail
                else:
                    session.add(AlarmRow(name=name, detail=detail))
                    log_event("alarm_raised", logging.ERROR, alarm=name, detail=detail)
            for name, alarm in active.items():
                if name not in on:
                    alarm.cleared_at = utcnow()
                    log_event("alarm_cleared", logging.WARNING, alarm=name)
    return up, data


def add_ops_routes(app: FastAPI) -> None:
    app.state.alarm_lock = threading.Lock()

    def record(method: str, route: str, status: int, duration_ms: int) -> None:
        if route.startswith("/api/ops") or "." in route or route == "/":
            return  # the Operations page and static files would drown the real traffic
        with app.state.sessions.begin() as session:
            session.add(RequestRow(method=method, route=route[:100], status=status,
                                   duration_ms=duration_ms))

    async def watch() -> None:
        while True:
            try:
                await asyncio.to_thread(check, app)
            except Exception as error:  # keep watching
                log_event("alarm_check_failed", logging.ERROR, error=type(error).__name__)
            await asyncio.sleep(CHECK_SECONDS)

    app.state.on_request, app.state.background = record, watch

    @app.post("/reviews")
    def report_review(request: Request, body: ReviewReport,
                      principal: Principal = Depends(current_principal)):
        if principal.role != "agent_service":
            forbid(request, principal)
        with app.state.sessions.begin() as session:
            new = session.get(ReviewRow, body.run_id) is None
            if new:
                session.add(ReviewRow(**body.model_dump()))
        audit(request, principal.user_id, principal.role, "ok" if new else "replayed")
        return {"recorded": new}

    @app.get("/api/ops")
    def operations(request: Request, principal: Principal = Depends(current_principal)):
        if not can_read(principal.role, "audit"):
            forbid(request, principal)
        up, data = check(app)
        try:
            counts = upstream.call(request, principal, "claims", "GET", "/ops/confirmations").json()
        except Exception:
            counts = None  # the page must still load when ClaimsManagement is down
        if counts:
            compared = counts["confirmed"] + counts["overridden"]
            counts["rate"] = counts["confirmed"] / compared if compared else None
            counts["target"] = CONFIRMATION_TARGET
        with app.state.sessions() as session:
            alarms = session.scalars(select(AlarmRow).order_by(AlarmRow.id.desc()).limit(20)).all()
        audit(request, principal.user_id, principal.role, "ok")
        return {
            "services": [{"name": SERVICES[name], "up": ok} for name, ok in up.items()],
            **data,
            "targets": {"p95_ms": SLOW_P95_MS, "median_ms": SLOW_MEDIAN_MS},
            "confirmations": counts,
            "alarms": [{"name": a.name, "detail": a.detail, "raised_at": a.raised_at,
                        "cleared_at": a.cleared_at} for a in alarms],
        }
