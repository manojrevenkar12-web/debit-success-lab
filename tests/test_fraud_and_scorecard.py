import json

from debitlab.core.settings import ROOT
from debitlab.governance.scorecard import scorecard
from debitlab.models.fraud import build, costs, rules


def test_cost_thresholds_beat_rules_and_approving_everyone(fraud1) -> None:  # type: ignore[no-untyped-def]
    d = fraud1["decisions"]
    c = d["model_cost_thresholds"]["net_cost_per_1k_mandates"]
    assert c < d["approve_all"]["net_cost_per_1k_mandates"]
    assert c < d["rules"]["net_cost_per_1k_mandates"] / 3
    assert d["rules"]["good_payers_lost_per_1k"] > 10 * max(d["model_cost_thresholds"]["good_payers_lost_per_1k"], 0.5)
    assert 0.7 < fraud1["auc"] < 0.95
    assert fraud1["thresholds"]["step_up"] <= fraud1["thresholds"]["block"]


def test_labels_arrive_late_and_costs_add_up() -> None:
    m = build(1)
    assert (m.label_day[m.fraud] > m.created[m.fraud]).all()
    import numpy as np

    approve = costs(m, np.zeros(len(m.fraud), dtype=int))
    block = costs(m, np.full(len(m.fraud), 2))
    assert approve["good_payers_lost_per_1k"] == 0 and block["fraud_caught_share"] == 1
    assert rules(m).mean() < 0.2


def test_scorecard_statuses(seed1, fraud1) -> None:  # type: ignore[no-untyped-def]
    r = {"failure_model": seed1["failure_model"], "collections": seed1["designs"], "fraud": fraud1["decisions"]}
    rows = {x["model"]: x for x in scorecard(r)}
    assert rows["retry_timing"]["status"] == "green"
    assert rows["failure_predictor"]["status"] in ("amber", "green")
    assert all(x["owner"] for x in rows.values())
    bad = json.loads(json.dumps(r))
    bad["collections"]["retry_model"]["recovered_share"] = 0.1
    assert {x["model"]: x for x in scorecard(bad)}["retry_timing"]["status"] == "red"
    assert (ROOT / "config" / "registry.yaml").exists()
