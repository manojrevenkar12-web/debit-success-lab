import numpy as np

from debitlab.models.success import calibration_error, psi


def test_retry_model_recovers_more_with_fewer_attempts(seed1) -> None:  # type: ignore[no-untyped-def]
    d = seed1["designs"]
    m, f, n = d["retry_model"], d["fixed_retries"], d["no_retries"]
    assert n["recovered_share"] == 0
    assert m["recovered_share"] > f["recovered_share"] + 0.05
    assert m["attempts_per_failure"] < f["attempts_per_failure"]
    assert m["cancellations_per_1k_failures"] < f["cancellations_per_1k_failures"]
    assert m["net_per_10k_collections"] > f["net_per_10k_collections"] > n["net_per_10k_collections"]


def test_each_part_matters(seed1) -> None:  # type: ignore[no-untyped-def]
    d = seed1["designs"]
    m = d["retry_model"]
    assert d["no_stop_rule"]["attempts_per_failure"] > m["attempts_per_failure"]
    assert d["no_open_banking"]["recovered_share"] < m["recovered_share"]
    assert d["trained_on_fixed_retries"]["recovered_share"] < m["recovered_share"]
    assert d["payday_rule"]["recovered_share"] > d["fixed_retries"]["recovered_share"]
    assert d["retry_model_smart_charge"]["first_attempt_failure_rate"] < m["first_attempt_failure_rate"]


def test_failure_model_is_good_but_the_squeeze_shows(seed1) -> None:  # type: ignore[no-untyped-def]
    fm = seed1["failure_model"]
    assert fm["auc"] > 0.78
    assert fm["failure_rate_after_drift"] > fm["predicted_failure_rate_after_drift"] * 1.2
    assert fm["calibration_error_after_drift"] > fm["calibration_error"]


def test_metrics_helpers() -> None:
    y = np.array([0, 0, 1, 1])
    assert calibration_error(y, np.array([0.0, 0.0, 1.0, 1.0]), bins=2) == 0
    a = np.random.default_rng(0).normal(0, 1, 5000)
    assert psi(a, a) < 0.01 and psi(a, a + 1) > 0.2
