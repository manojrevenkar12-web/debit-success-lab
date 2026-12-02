"""Months of Direct Debit collections for one seed, under each design, scored against the payers' truth.

History months build what the platform knows and the training data (retries spread over the window, or only on
the fixed rule's days for the ablation). Scored months run each design on the same payers and the same luck."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import numpy as np

from debitlab.core.rng import rng
from debitlab.core.settings import settings
from debitlab.models.success import auc, calibration_error, fit, psi
from debitlab.world.history import History, first_features, retry_features
from debitlab.world.payers import Money, Payers, build


@dataclass(frozen=True)
class Design:
    retries: str = "model"  # none | fixed | payday_rule | model
    smart_charge: bool = False
    open_banking: bool = True
    stop_rule: bool = True
    training_logs: str = "explore"  # explore | fixed


@dataclass
class Trained:
    first: Any
    retry: Any
    first_test: dict[str, float] = field(default_factory=dict)


def _log_retries(p: Payers, h: History, money: Money, month: int, failed: np.ndarray, policy: str, seed: int) -> np.ndarray:
    """History months: how retries were spread. Returns who was recovered."""
    r = settings().retry
    idx = np.where(failed)[0]
    g = rng(seed, "logging", policy, month)
    recovered = np.zeros(p.n, dtype=bool)
    alive = idx.copy()
    last_k = np.zeros(len(idx), dtype=int)
    for attempt in range(1, r["max_attempts"] + 1):
        if not len(alive):
            break
        pos = np.searchsorted(idx, alive)
        if policy == "explore":
            k = last_k[pos] + g.integers(1, max(2, r["window_days"] // r["max_attempts"]) + 1, len(alive))
        else:
            k = np.full(len(alive), r["fixed_rule_days"][attempt - 1])
        k = np.minimum(k, r["window_days"])
        day = p.charge_day[alive] + k
        full_day = p.charge_day.copy()
        full_day[alive] = day
        ok = money.succeeds(full_day)[alive]
        h.rows_retry.append(retry_features(p, h, money, month, alive, k, attempt))
        h.labels_retry.append(ok.astype(int))
        recovered[alive[ok]] = True
        h.record_success_day(np.isin(np.arange(p.n), alive[ok]), ((full_day - 1) % 30) + 1)
        last_k[pos] = k
        alive = alive[~ok & (k < r["window_days"])]
    return recovered


def build_history(p: Payers, seed: int, policy: str) -> History:
    h = History.empty(p.n)
    for month in range(int(settings().world["history_months"])):
        money = Money(p, seed, month)
        h.rows_first.append(first_features(p, h, month, p.charge_day))
        ok = money.succeeds(p.charge_day)
        h.labels_first.append((~ok).astype(int))
        rec = _log_retries(p, h, money, month, ~ok, policy, seed)
        h.n_fail += ~ok
        h.n_ok += ok | rec
        h.failed_last = ~ok
    return h


def train(h: History, seed: int) -> Trained:
    xf, yf = np.vstack(h.rows_first), np.concatenate(h.labels_first)
    xr, yr = np.vstack(h.rows_retry), np.concatenate(h.labels_retry)
    return Trained(fit(xf, yf, seed), fit(xr, yr, seed))


def _plan_day(p: Payers, h: History, t: Trained, month: int, d: Design) -> np.ndarray:
    """Charge day per payer: the merchant's day, or shifted up to N days when the failure model sees high risk."""
    day = p.charge_day.copy()
    if not d.smart_charge:
        return day
    e = settings().engine["smart_charge"]
    base = t.first.predict_proba(first_features(p, h, month, day, d.open_banking))[:, 1]
    best, best_p = day.copy(), base.copy()
    for s in range(1, int(e["max_shift_days"]) + 1):
        ps = t.first.predict_proba(first_features(p, h, month, day + s, d.open_banking))[:, 1]
        better = (base > e["risk_threshold"]) & (ps < best_p)
        best = np.where(better, day + s, best)
        best_p = np.where(better, ps, best_p)
    return best


def run_design(p: Payers, h0: History, t: Trained, seed: int, d: Design) -> dict[str, float]:
    r, w = settings().retry, settings().world
    h = h0.copy()
    cancelled = np.zeros(p.n, dtype=bool)
    closed = np.zeros(p.n, dtype=bool)
    out = {
        k: 0.0
        for k in (
            "scheduled",
            "scheduled_eur",
            "first_fail",
            "failed_eur",
            "recovered_eur",
            "attempts",
            "failed_attempts",
            "cancellations",
            "lost_value_eur",
            "recovered_count",
        )
    }
    months = range(int(w["history_months"]), int(w["months"]))
    for month in months:
        money = Money(p, seed, month)
        closed |= money.closed
        money.closed = closed
        active = ~cancelled
        day = _plan_day(p, h, t, month, d)
        ok = money.succeeds(day) & active
        failed = active & ~ok
        out["scheduled"] += active.sum()
        out["scheduled_eur"] += p.amount[active].sum()
        out["first_fail"] += failed.sum()
        out["failed_eur"] += p.amount[failed].sum()
        alive = np.where(failed)[0]
        last_k = np.zeros(p.n, dtype=int)
        recovered = np.zeros(p.n, dtype=bool)
        for attempt in range(1, r["max_attempts"] + 1):
            if d.retries == "none" or not len(alive):
                break
            if d.retries == "fixed":
                k = np.full(len(alive), r["fixed_rule_days"][attempt - 1])
                go = np.ones(len(alive), dtype=bool)
            elif d.retries == "payday_rule":
                ob = p.open_banking[alive] & d.open_banking
                from debitlab.world.payers import days_since_payday  # local: rule only

                cand = np.arange(1, r["window_days"] + 1)
                sub_ds = np.stack([days_since_payday(p, month, ((day + c - 1) % 30) + 1)[alive] for c in cand], axis=1)
                after_payday = np.argmax((sub_ds <= 1) & (cand[None, :] > last_k[alive][:, None]), axis=1) + 1
                has = ((sub_ds <= 1) & (cand[None, :] > last_k[alive][:, None])).any(axis=1)
                hist = h.success_dom[alive] > 0
                hist_k = (h.success_dom[alive] - ((day[alive] - 1) % 30 + 1)) % 30
                hist_ok = hist & (hist_k > last_k[alive]) & (hist_k <= r["window_days"])
                fixed = np.array(r["fixed_rule_days"])[attempt - 1]
                k = np.where(ob & has, after_payday, np.where(hist_ok, hist_k, np.maximum(fixed, last_k[alive] + 1)))
                go = np.ones(len(alive), dtype=bool)
            else:
                cand = np.arange(1, r["window_days"] + 1)
                probs = np.zeros((len(alive), len(cand)))
                for col, c in enumerate(cand):
                    x = retry_features(p, h, money, month, alive, np.full(len(alive), c), attempt, d.open_banking)
                    probs[:, col] = t.retry.predict_proba(x)[:, 1]
                probs[cand[None, :] <= last_k[alive][:, None]] = -1
                pick = probs.argmax(axis=1)
                k = cand[pick]
                best = probs[np.arange(len(alive)), pick]
                go = best >= (r["min_success_probability"] if d.stop_rule else -0.5)
            alive, k = alive[go], np.minimum(k[go], r["window_days"])
            if not len(alive):
                break
            try_day = day.copy()
            try_day[alive] = day[alive] + k
            ok_r = money.succeeds(try_day)[alive]
            out["attempts"] += len(alive)
            out["failed_attempts"] += (~ok_r).sum()
            recovered[alive[ok_r]] = True
            h.record_success_day(np.isin(np.arange(p.n), alive[ok_r]), ((try_day - 1) % 30) + 1)
            # each failed attempt can push the payer to cancel the mandate
            gc = rng(seed, "cancel", month, attempt)
            quit_ = (~ok_r) & (gc.random(p.n)[alive] < w["cancel_after_failure"])
            cancelled[alive[quit_]] = True
            out["cancellations"] += quit_.sum()
            out["lost_value_eur"] += (p.amount[alive[quit_]] * r["cancel_value_months"]).sum()
            last_k[alive] = k
            alive = alive[~ok_r & ~quit_ & (k < r["window_days"])]
        out["recovered_eur"] += p.amount[recovered].sum()
        out["recovered_count"] += recovered.sum()
        h.n_fail += failed
        h.n_ok += ok | recovered
        h.failed_last = failed
    f = max(out["first_fail"], 1)
    cost = out["failed_attempts"] * r["failed_attempt_cost_eur"]
    collected = out["scheduled_eur"] - out["failed_eur"] + out["recovered_eur"]
    return {
        "scheduled": out["scheduled"],
        "collected_share": collected / max(out["scheduled_eur"], 1),
        "net_collected_eur": collected - cost - out["lost_value_eur"],
        "net_per_10k_collections": (collected - cost - out["lost_value_eur"]) / max(out["scheduled"], 1) * 10_000,
        "failures": out["first_fail"],
        "first_attempt_failure_rate": out["first_fail"] / max(out["scheduled"], 1),
        "recovered_share": out["recovered_eur"] / max(out["failed_eur"], 1),
        "recovered_eur": out["recovered_eur"],
        "failed_eur": out["failed_eur"],
        "attempts_per_failure": out["attempts"] / f,
        "failed_attempts_per_failure": out["failed_attempts"] / f,
        "cancellations_per_1k_failures": out["cancellations"] / f * 1000,
        "attempt_cost_eur": cost,
        "lost_value_eur": out["lost_value_eur"],
        "net_value_eur": out["recovered_eur"] - cost - out["lost_value_eur"],
        "net_value_per_1k_failures": (out["recovered_eur"] - cost - out["lost_value_eur"]) / f * 1000,
    }


DESIGNS: dict[str, Design] = {
    "no_retries": Design(retries="none"),
    "fixed_retries": Design(retries="fixed"),
    "payday_rule": Design(retries="payday_rule"),
    "retry_model": Design(),
    "retry_model_smart_charge": Design(smart_charge=True),
    "no_open_banking": Design(open_banking=False),
    "no_stop_rule": Design(stop_rule=False),
    "trained_on_fixed_retries": Design(training_logs="fixed"),
}


def first_model_report(p: Payers, h: History, t: Trained, seed: int) -> dict[str, float]:
    """Failure model on the scored months with fixed dates: discrimination, calibration, drift late in the period."""
    w = settings().world
    xs, ys, months = [], [], []
    for month in range(int(w["history_months"]), int(w["months"])):
        money = Money(p, seed, month)
        x = first_features(p, h, month, p.charge_day)
        xs.append(x)
        ys.append((~money.succeeds(p.charge_day)).astype(int))
        months.append(np.full(len(x), month))
    x, y, mo = np.vstack(xs), np.concatenate(ys), np.concatenate(months)
    prob = t.first.predict_proba(x)[:, 1]
    late = mo >= w["drift"]["from_month"]
    train_scores = t.first.predict_proba(np.vstack(h.rows_first))[:, 1]
    return {
        "auc": auc(y, prob),
        "auc_before_drift": auc(y[~late], prob[~late]),
        "auc_after_drift": auc(y[late], prob[late]),
        "calibration_error": calibration_error(y, prob),
        "calibration_error_after_drift": calibration_error(y[late], prob[late]),
        "predicted_failure_rate_after_drift": float(prob[late].mean()),
        "failure_rate_before_drift": float(y[~late].mean()),
        "failure_rate_after_drift": float(y[late].mean()),
        "score_psi_after_drift": psi(train_scores, prob[late]),
    }


def run_seed(seed: int) -> dict[str, Any]:
    p = build(seed)
    hist = {pol: build_history(p, seed, pol) for pol in ("explore", "fixed")}
    trained = {pol: train(h, seed) for pol, h in hist.items()}
    designs = {}
    for name, d in DESIGNS.items():
        designs[name] = run_design(p, hist[d.training_logs], trained[d.training_logs], seed, d)
    retry_rows = np.vstack(hist["explore"].rows_retry)
    return {
        "designs": designs,
        "failure_model": first_model_report(p, hist["explore"], trained["explore"], seed),
        "training_rows": {"first": int(sum(len(x) for x in hist["explore"].rows_first)), "retry": len(retry_rows)},
    }
