"""Dashboard data: held-out results plus one failed collection traced day by day, under fixed retries and the model."""

from __future__ import annotations

import json
from typing import Any

import numpy as np

from debitlab.core.settings import ROOT, settings
from debitlab.lab.collections import build_history, train
from debitlab.world.history import retry_features
from debitlab.world.payers import CATEGORIES, Money, build, days_since_payday


def example(seed: int) -> dict[str, Any]:
    """A payer whose collection failed, where fixed retries waste attempts and the model picks the day after payday."""
    r = settings().retry
    p = build(seed)
    h = build_history(p, seed, "explore")
    t = train(h, seed)
    month = int(settings().world["history_months"])
    money = Money(p, seed, month)
    failed = np.where(~money.succeeds(p.charge_day) & ~p.biweekly & p.open_banking & ~money.closed)[0]
    for i in failed:

        def ok(k: int, i: int = i) -> bool:
            d = p.charge_day.copy()
            d[i] += k
            return bool(money.succeeds(d)[i])

        fixed = [(k, ok(k)) for k in r["fixed_rule_days"]]
        cand = np.arange(1, r["window_days"] + 1)
        idx = np.array([i])
        probs = [float(t.retry.predict_proba(retry_features(p, h, money, month, idx, np.array([k]), 1))[0, 1]) for k in cand]
        k_model = int(cand[int(np.argmax(probs))])
        if not fixed[0][1] and ok(k_model) and k_model != r["fixed_rule_days"][0]:
            days = np.arange(int(p.charge_day[i]) - 3, int(p.charge_day[i]) + r["window_days"] + 1)
            left = [float(money.left(np.full(p.n, d))[i]) for d in days]
            payday_offsets = [int(d - p.charge_day[i]) for d in days if days_since_payday(p, month, ((d - 1) % 30) + 1)[i] == 0]
            return {
                "category": CATEGORIES[int(p.category[i])],
                "amount_eur": float(p.amount[i]),
                "charge_day": int(p.charge_day[i]),
                "days": [int(d - p.charge_day[i]) for d in days],
                "balance_eur": [round(x, 2) for x in left],
                "payday_offsets": payday_offsets,
                "fixed": [{"day": k, "paid": s} for k, s in fixed],
                "model": {"day": k_model, "paid": True, "probabilities": [round(x, 3) for x in probs]},
            }
    return {}


def write_snapshot(split: str = "heldout") -> None:
    r = json.loads((ROOT / "results" / f"{split}.json").read_text())
    r["example"] = example(int(r["seeds"][0]))
    out = ROOT / "ui" / "public" / "snapshot.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(r, separators=(",", ":")))
