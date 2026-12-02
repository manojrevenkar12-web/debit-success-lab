"""Payer fraud at mandate setup: features, delayed labels, and a decision (approve, step up, block) priced in euros."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np

from debitlab.core.rng import rng
from debitlab.core.settings import settings
from debitlab.models.success import auc, fit
from debitlab.world.payers import CATEGORIES

FEATURES = [
    "name_match",
    "mandates_on_account",
    "email_age_days",
    "amount_ratio",
    "signup_hour",
    "device_payers",
    "account_age_days",
    "category",
]


@dataclass
class Mandates:
    x: np.ndarray
    fraud: np.ndarray
    created: np.ndarray  # day
    label_day: np.ndarray  # when the indemnity claim would arrive (fraud only)
    amount: np.ndarray


def build(seed: int) -> Mandates:
    f = settings().fraud
    g = rng(seed, "mandates")
    n = int(f["mandates_per_seed"])
    fraud = g.random(n) < f["fraud_share"]
    looks_clean = fraud & (g.random(n) < 0.3)  # first-party fraud and good forgeries look like anyone else
    bad = fraud & ~looks_clean
    # signals overlap: families share accounts and devices, people open new email addresses, names get abbreviated
    name = np.where(bad, g.beta(3.5, 2.5, n), g.beta(7, 1.6, n))
    mand = 1 + np.where(bad, g.poisson(0.9, n), g.poisson(0.25, n))
    email = np.where(bad, g.lognormal(3.0, 1.6, n), g.lognormal(5.5, 1.8, n))
    amount_ratio = np.where(bad, g.lognormal(0.25, 0.45, n), g.lognormal(0, 0.4, n))
    hour = np.where(g.random(n) < np.where(bad, 0.35, 0.08), g.integers(0, 6, n), g.integers(6, 24, n))
    device = 1 + np.where(bad, g.poisson(0.8, n), g.poisson(0.2, n))
    acct = np.where(bad, g.lognormal(4.5, 1.5, n), g.lognormal(6.3, 1.4, n))
    cat = g.integers(0, len(CATEGORIES), n)
    x = np.column_stack([name, mand, email, amount_ratio, hour, device, acct, cat]).astype(float)
    med = np.array([settings().world["merchants"][c][1] for c in CATEGORIES], dtype=float)[cat]
    created = g.uniform(0, 360, n)
    delay = g.uniform(float(f["label_delay_days"][0]), float(f["label_delay_days"][1]), n)
    return Mandates(x, fraud, created, np.where(fraud, created + delay, np.inf), med * amount_ratio)


def rules(m: Mandates) -> np.ndarray:
    r = settings().fraud["rules"]
    return (m.x[:, 0] < r["name_match_below"]) | (m.x[:, 1] > r["mandates_per_account_above"]) | (m.x[:, 2] < r["email_age_days_below"])


def costs(m: Mandates, decision: np.ndarray) -> dict[str, float]:
    """decision: 0 approve, 1 step up, 2 block. Euros lost and good payers lost."""
    f = settings().fraud
    su = f["step_up"]
    g = rng("stepup")
    u = g.random(len(decision))
    fraud_loss = m.amount * f["amount_months_before_claim"] + f["indemnity_fee_eur"]
    lost_fraud = np.where(m.fraud & ((decision == 0) | ((decision == 1) & (u > su["catches_fraud"]))), fraud_loss, 0.0)
    good_lost = ~m.fraud & ((decision == 2) | ((decision == 1) & (u < su["good_payer_drop_off"])))
    n = len(decision)
    total = lost_fraud.sum() + good_lost.sum() * f["good_payer_value_eur"]
    caught = m.fraud & (decision > 0) & ~((decision == 1) & (u > su["catches_fraud"]))
    return {
        "fraud_eur_lost_per_1k": float(lost_fraud.sum() / n * 1000),
        "good_payers_lost_per_1k": float(good_lost.sum() / n * 1000),
        "fraud_caught_share": float(caught.sum() / max(m.fraud.sum(), 1)),
        "net_cost_per_1k_mandates": float(total / n * 1000),
        "stepped_up_share": float((decision == 1).mean()),
        "blocked_share": float((decision == 2).mean()),
    }


def _decide(p: np.ndarray, t_step: float, t_block: float) -> np.ndarray:
    return np.where(p >= t_block, 2, np.where(p >= t_step, 1, 0))


def tune(m: Mandates, p: np.ndarray, step_up: bool) -> tuple[float, float]:
    """Thresholds that minimise euros lost on a validation slice."""
    grid = np.unique(np.quantile(p, np.linspace(0.5, 0.9995, 120)))
    best, arg = np.inf, (1.0, 1.0)
    for tb in grid:
        for ts in grid[grid <= tb] if step_up else [tb]:
            c = costs(m, _decide(p, ts, tb))["net_cost_per_1k_mandates"]
            if c < best:
                best, arg = c, (float(ts), float(tb))
    return arg


def _slice(m: Mandates, mask: np.ndarray) -> Mandates:
    return Mandates(m.x[mask], m.fraud[mask], m.created[mask], m.label_day[mask], m.amount[mask])


def run(seed: int) -> dict[str, Any]:
    f = settings().fraud
    m = build(seed)
    cutoff = f["training_cutoff_day"]
    mature = m.created <= cutoff - f["label_delay_days"][1]  # every claim for these has arrived
    seen = m.created <= cutoff
    test = ~seen
    y_naive = (m.label_day <= cutoff).astype(int)  # recent fraud not yet claimed looks good
    # mature labels: train on the older part, tune thresholds on the rest of the mature window
    tr = mature & (m.created < (cutoff - f["label_delay_days"][1]) * 0.7)
    va = mature & ~tr
    model = fit(m.x[tr], m.fraud[tr].astype(int), seed)
    naive = fit(m.x[seen], y_naive[seen], seed)
    pv = model.predict_proba(m.x[va])[:, 1]
    pt = model.predict_proba(m.x[test])[:, 1]
    pn = naive.predict_proba(m.x[test])[:, 1]
    vs, ts = _slice(m, va), _slice(m, test)
    ts_cost, tb_cost = tune(vs, pv, step_up=True)
    _, tb_bin = tune(vs, pv, step_up=False)
    pnv = naive.predict_proba(m.x[va])[:, 1]
    ns, nb = tune(vs, pnv, step_up=True)
    out = {
        "rules": costs(ts, np.where(rules(ts), 2, 0)),
        "model_at_0.5": costs(ts, np.where(pt >= 0.5, 2, 0)),
        "model_cost_thresholds": costs(ts, _decide(pt, ts_cost, tb_cost)),
        "no_step_up": costs(ts, _decide(pt, tb_bin, tb_bin)),
        "trained_on_unripe_labels": costs(ts, _decide(pn, ns, nb)),
    }
    out["approve_all"] = costs(ts, np.zeros(test.sum(), dtype=int))
    return {
        "decisions": out,
        "auc": auc(ts.fraud.astype(int), pt),
        "auc_unripe_labels": auc(ts.fraud.astype(int), pn),
        "thresholds": {"step_up": ts_cost, "block": tb_cost},
        "test_mandates": int(test.sum()),
        "test_fraud": int(ts.fraud.sum()),
    }
