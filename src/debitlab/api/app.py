"""HTTP service: plan a retry for a failed collection, decide on a new mandate, show the model scorecard."""

from __future__ import annotations

import json
from functools import cache
from typing import Any, Literal

import numpy as np
from fastapi import FastAPI, HTTPException
from fastapi.responses import PlainTextResponse
from prometheus_client import CollectorRegistry, Counter, generate_latest
from pydantic import BaseModel, Field

from debitlab.core.settings import ROOT, settings
from debitlab.lab.collections import build_history, train
from debitlab.models import fraud
from debitlab.world.payers import CATEGORIES, build

app = FastAPI(title="Debit success lab", version="0.1.0")
REGISTRY = CollectorRegistry()
DECISIONS = Counter("debitlab_decisions_total", "Decisions served", ["kind", "outcome"], registry=REGISTRY)


@cache
def models() -> dict[str, Any]:
    """Trains on the first dev seed's history at start-up; production loads the registered Vertex AI models instead."""
    seed = int(settings().engine["seeds"]["dev"][0])
    p = build(seed)
    t = train(build_history(p, seed, "explore"), seed)
    f = fraud.build(seed)
    cutoff = settings().fraud["training_cutoff_day"] - settings().fraud["label_delay_days"][1]
    mature = f.created <= cutoff
    fm = fraud.fit(f.x[mature], f.fraud[mature].astype(int), seed)
    return {"retry": t.retry, "fraud": fm}


class RetryIn(BaseModel):
    amount_eur: float = Field(gt=0, le=100_000)
    category: Literal["gym", "saas", "utility", "insurance", "charity"]
    charge_day: int = Field(ge=1, le=30)
    attempt: int = Field(default=1, ge=1, le=3)
    last_retry_day: int = Field(default=0, ge=0, le=14)
    past_failures: int = Field(default=0, ge=0)
    success_day_of_month: int | None = Field(default=None, ge=1, le=30)
    open_banking: dict[str, float] | None = None  # {"days_since_payday_at_charge": .., "cycle_days": .., "balance_eur": ..}


class MandateIn(BaseModel):
    name_match: float = Field(ge=0, le=1)
    mandates_on_account: int = Field(ge=1)
    email_age_days: float = Field(ge=0)
    amount_ratio: float = Field(gt=0)
    signup_hour: int = Field(ge=0, le=23)
    device_payers: int = Field(ge=1)
    account_age_days: float = Field(ge=0)
    category: Literal["gym", "saas", "utility", "insurance", "charity"]


@app.get("/healthz")
def healthz() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/metrics", response_class=PlainTextResponse)
def metrics() -> str:
    return generate_latest(REGISTRY).decode()


@app.post("/v1/retry-plan")
def retry_plan(r: RetryIn) -> dict[str, Any]:
    cfg = settings().retry
    ks = np.arange(r.last_retry_day + 1, cfg["window_days"] + 1)
    if not len(ks):
        return {"decision": "stop", "reason": "retry window used up", "candidates": []}
    dom = ((r.charge_day + ks - 1) % 30) + 1
    ob = r.open_banking or {}
    if ob:
        cyc = float(ob.get("cycle_days", 30))
        ds = (ob.get("days_since_payday_at_charge", 0) + ks) % cyc
        ratio = np.clip(ob.get("balance_eur", 0.0) / r.amount_eur, -20, 20)
    else:
        cyc, ds, ratio = -1.0, np.full(len(ks), -1.0), -99.0
    dfs = (dom - r.success_day_of_month) % 30 if r.success_day_of_month else np.full(len(ks), -1)
    x = np.column_stack(
        [
            ks,
            dom,
            ds,
            np.full(len(ks), cyc),
            dfs,
            np.full(len(ks), r.past_failures),
            np.full(len(ks), r.amount_eur),
            np.full(len(ks), CATEGORIES.index(r.category)),
            np.full(len(ks), r.attempt),
            np.full(len(ks), ratio),
            np.full(len(ks), r.charge_day),
        ]
    ).astype(float)
    p = models()["retry"].predict_proba(x)[:, 1]
    best = int(np.argmax(p))
    cands = [{"days_after_charge": int(k), "success_probability": round(float(q), 4)} for k, q in zip(ks, p, strict=True)]
    if p[best] < cfg["min_success_probability"]:
        DECISIONS.labels("retry", "stop").inc()
        return {"decision": "stop", "reason": "no day is likely to work; ask the merchant to contact the payer", "candidates": cands}
    DECISIONS.labels("retry", "retry").inc()
    return {"decision": "retry", "days_after_charge": int(ks[best]), "success_probability": round(float(p[best]), 4), "candidates": cands}


@app.post("/v1/mandates/decision")
def mandate_decision(m: MandateIn) -> dict[str, Any]:
    x = np.array(
        [
            [
                m.name_match,
                m.mandates_on_account,
                m.email_age_days,
                m.amount_ratio,
                m.signup_hour,
                m.device_payers,
                m.account_age_days,
                CATEGORIES.index(m.category),
            ]
        ],
        dtype=float,
    )
    p = float(models()["fraud"].predict_proba(x)[0, 1])
    th = scorecard_data().get("fraud_model", {}).get("thresholds") or {"step_up": 0.15, "block": 0.9}
    outcome = "block" if p >= th["block"] else "step_up" if p >= th["step_up"] else "approve"
    DECISIONS.labels("mandate", outcome).inc()
    return {"decision": outcome, "fraud_probability": round(p, 4), "thresholds": th}


class PubSubPush(BaseModel):
    message: dict[str, Any]
    subscription: str = ""


@app.post("/v1/events/failed-collection")
def failed_collection(ev: PubSubPush) -> dict[str, Any]:
    """Pub/Sub push: one failed collection in, a retry plan out (written to BigQuery `decisions` in production)."""
    import base64

    try:
        body = json.loads(base64.b64decode(ev.message["data"]))
        return retry_plan(RetryIn(**body))
    except (KeyError, ValueError) as e:  # malformed events go to the dead-letter topic after retries
        raise HTTPException(400, f"bad event: {type(e).__name__}") from e


@cache
def scorecard_data() -> dict[str, Any]:
    path = ROOT / "results" / "heldout.json"
    if not path.exists():
        return {}
    data: dict[str, Any] = json.loads(path.read_text())
    return data


@app.get("/v1/scorecard")
def get_scorecard() -> list[dict[str, Any]]:
    d = scorecard_data()
    if not d:
        raise HTTPException(404, "no held-out results yet; run `debitlab heldout`")
    out: list[dict[str, Any]] = d["scorecard"]
    return out
