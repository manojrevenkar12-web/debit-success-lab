"""Dev and held-out runs: collections under every design, the failure model's health, payer fraud decisions,
and the manager's scorecard. Written to results/."""

from __future__ import annotations

import json
from typing import Any

import numpy as np

from debitlab.core.settings import ROOT, config_hash, settings
from debitlab.governance.scorecard import scorecard
from debitlab.lab.collections import run_seed
from debitlab.models import fraud

SUMS = ("scheduled", "failures", "recovered_eur", "failed_eur", "attempt_cost_eur", "lost_value_eur", "net_value_eur", "net_collected_eur")


def _mean(rows: list[dict[str, float]]) -> dict[str, float]:
    out: dict[str, float] = {}
    for k in rows[0]:
        vals = [float(r[k]) for r in rows]
        out[k] = float(np.sum(vals)) if k in SUMS else float(np.mean(vals))
    return out


def run_split(split: str) -> dict[str, Any]:
    seeds = list(settings().engine["seeds"][split])
    col = [run_seed(s) for s in seeds]
    fr = [fraud.run(s) for s in seeds]
    designs = list(col[0]["designs"])
    out: dict[str, Any] = {
        "split": split,
        "seeds": seeds,
        "config_hash": config_hash(),
        "payers": int(settings().world["payers_per_seed"]) * len(seeds),
        "scored_months": int(settings().world["months"]) - int(settings().world["history_months"]),
        "collections": {d: _mean([c["designs"][d] for c in col]) for d in designs},
        "failure_model": _mean([c["failure_model"] for c in col]),
        "training_rows": col[0]["training_rows"],
        "fraud": {d: _mean([f["decisions"][d] for f in fr]) for d in fr[0]["decisions"]},
        "fraud_model": {
            "auc": float(np.mean([f["auc"] for f in fr])),
            "auc_unripe_labels": float(np.mean([f["auc_unripe_labels"] for f in fr])),
            "test_mandates": int(sum(f["test_mandates"] for f in fr)),
            "test_fraud": int(sum(f["test_fraud"] for f in fr)),
            "thresholds": fr[0]["thresholds"],
        },
    }
    out["scorecard"] = scorecard(out)
    path = ROOT / "results" / f"{split}.json"
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(out, indent=1) + "\n")
    return out
