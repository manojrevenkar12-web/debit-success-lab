"""The manager's view: each model against the objective and guardrails its owner signed up to in
config/registry.yaml. Green meets everything, amber misses a guardrail, red misses the objective."""

from __future__ import annotations

from typing import Any

from debitlab.core.settings import settings


def _check(name: str, value: float, limit: float, kind: str) -> dict[str, Any]:
    ok = value <= limit if kind == "max" else value >= limit
    return {"name": name, "value": value, "limit": limit, "kind": kind, "ok": bool(ok)}


def scorecard(r: dict[str, Any]) -> list[dict[str, Any]]:
    reg = settings().registry["models"]
    fm, rt, fr = r["failure_model"], r["collections"]["retry_model"], r["fraud"]["model_cost_thresholds"]
    gap = abs(fm["failure_rate_after_drift"] - fm["predicted_failure_rate_after_drift"]) / max(fm["failure_rate_after_drift"], 1e-9)
    rows = {
        "failure_predictor": (
            _check("AUC", fm["auc"], reg["failure_predictor"]["objective"]["target"], "min"),
            [
                _check(
                    "calibration error", fm["calibration_error"], reg["failure_predictor"]["guardrails"]["calibration_error_max"], "max"
                ),
                _check(
                    "score drift (PSI) after the squeeze",
                    fm["score_psi_after_drift"],
                    reg["failure_predictor"]["guardrails"]["psi_max"],
                    "max",
                ),
                _check(
                    "observed vs predicted failure rate after the squeeze",
                    gap,
                    reg["failure_predictor"]["guardrails"]["failure_rate_gap_max"],
                    "max",
                ),
            ],
        ),
        "retry_timing": (
            _check("recovered share", rt["recovered_share"], reg["retry_timing"]["objective"]["target"], "min"),
            [
                _check(
                    "cancellations per 1k failures",
                    rt["cancellations_per_1k_failures"],
                    reg["retry_timing"]["guardrails"]["cancellations_per_1k_failures_max"],
                    "max",
                ),
                _check(
                    "attempts per failure", rt["attempts_per_failure"], reg["retry_timing"]["guardrails"]["attempts_per_failure_max"], "max"
                ),
            ],
        ),
        "payer_fraud": (
            _check(
                "net cost vs approving everyone",
                fr["net_cost_per_1k_mandates"] / r["fraud"]["approve_all"]["net_cost_per_1k_mandates"],
                reg["payer_fraud"]["objective"]["target_max"],
                "max",
            ),
            [
                _check(
                    "good payers lost per 1k",
                    fr["good_payers_lost_per_1k"],
                    reg["payer_fraud"]["guardrails"]["good_payers_lost_per_1k_max"],
                    "max",
                )
            ],
        ),
    }
    out = []
    for name, (obj, guards) in rows.items():
        status = "red" if not obj["ok"] else ("amber" if not all(g["ok"] for g in guards) else "green")
        m = reg[name]
        out.append(
            {
                "model": name,
                "owner": m["owner"],
                "purpose": m["purpose"],
                "retrain": m["retrain"],
                "status": status,
                "objective": obj,
                "guardrails": guards,
            }
        )
    return out
