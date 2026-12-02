import numpy as np

from debitlab.world.history import History, first_features
from debitlab.world.payers import Money, build, cycle_len, days_since_payday


def test_build_is_deterministic() -> None:
    a, b = build(3), build(3)
    assert np.array_equal(a.payday, b.payday) and np.allclose(a.amount, b.amount)


def test_money_peaks_after_payday() -> None:
    p = build(2)
    m = Money(p, 2, 0)
    monthly = ~p.biweekly
    on_payday = m.left(p.payday)[monthly].mean()
    before = m.left(((p.payday - 3 - 1) % 30) + 1)[monthly].mean()
    assert on_payday > before
    assert np.all(days_since_payday(p, 0, p.payday)[monthly] == 0)
    assert set(np.unique(cycle_len(p))) <= {14, 30}


def test_failures_are_a_few_percent_and_rise_in_the_squeeze() -> None:
    p = build(1)
    early = np.mean([~Money(p, 1, m).succeeds(p.charge_day) for m in range(0, 3)])
    late = (~Money(p, 1, 7).succeeds(p.charge_day)).mean()
    assert 0.02 < early < 0.07 and late > early


def test_features_hide_truth_without_open_banking() -> None:
    p = build(1)
    x = first_features(p, History.empty(p.n), 0, p.charge_day, use_ob=False)
    assert np.all(x[:, 1] == -1) and np.all(x[:, 2] == -1)
    x2 = first_features(p, History.empty(p.n), 0, p.charge_day)
    assert np.all(x2[p.open_banking, 1] >= 0) and np.all(x2[~p.open_banking, 1] == -1)
