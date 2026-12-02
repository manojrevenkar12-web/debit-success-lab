"""What the payments platform knows about each payer: history of collections and retries, and the open-banking
view for payers who consented. Every model feature comes from here, never from the truth in `payers`."""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from debitlab.world.payers import DAYS, Money, Payers, cycle_len, days_since_payday


@dataclass
class History:
    n_fail: np.ndarray
    n_ok: np.ndarray
    success_dom: np.ndarray  # median-ish day of month of retry successes (0 = unknown)
    failed_last: np.ndarray
    rows_first: list[np.ndarray] = field(default_factory=list)
    labels_first: list[np.ndarray] = field(default_factory=list)
    rows_retry: list[np.ndarray] = field(default_factory=list)
    labels_retry: list[np.ndarray] = field(default_factory=list)

    @classmethod
    def empty(cls, n: int) -> History:
        return cls(np.zeros(n), np.zeros(n), np.zeros(n), np.zeros(n, dtype=bool))

    def copy(self) -> History:
        return History(self.n_fail.copy(), self.n_ok.copy(), self.success_dom.copy(), self.failed_last.copy())

    def record_success_day(self, who: np.ndarray, dom: np.ndarray) -> None:
        known = self.success_dom > 0
        blend = np.where(known, np.round((self.success_dom + dom) / 2), dom)
        self.success_dom = np.where(who, blend, self.success_dom)


FIRST_FEATURES = [
    "dom",
    "ob_days_since_payday",
    "ob_cycle_len",
    "days_from_success_dom",
    "n_fail",
    "n_ok",
    "amount",
    "category",
    "failed_last",
]
RETRY_FEATURES = [
    "k",
    "dom",
    "ob_days_since_payday",
    "ob_cycle_len",
    "days_from_success_dom",
    "n_fail",
    "amount",
    "category",
    "attempt",
    "ob_left_ratio",
    "charge_dom",
]


def _dom(day: np.ndarray) -> np.ndarray:
    return ((np.asarray(day) - 1) % DAYS) + 1


def first_features(p: Payers, h: History, month: int, day: np.ndarray, use_ob: bool = True) -> np.ndarray:
    ob = p.open_banking & use_ob
    dom = _dom(day)
    ds = np.where(ob, days_since_payday(p, month, dom), -1)
    cl = np.where(ob, cycle_len(p), -1)
    dfs = np.where(h.success_dom > 0, (dom - h.success_dom) % DAYS, -1)
    return np.column_stack([dom, ds, cl, dfs, h.n_fail, h.n_ok, p.amount, p.category, h.failed_last]).astype(float)


def retry_features(
    p: Payers, h: History, money: Money, month: int, idx: np.ndarray, k: np.ndarray, attempt: int, use_ob: bool = True
) -> np.ndarray:
    """Features for retrying the failed collections of payers `idx` on day charge_day + k."""
    ob = p.open_banking[idx] & use_ob
    day = p.charge_day[idx] + k
    dom = _dom(day)
    sub = Payers(
        len(idx),
        p.payday[idx],
        p.biweekly[idx],
        p.income[idx],
        p.buffer[idx],
        p.spend[idx],
        p.category[idx],
        p.amount[idx],
        p.charge_day[idx],
        p.open_banking[idx],
    )
    ds = np.where(ob, days_since_payday(sub, month, dom), -1)
    cl = np.where(ob, cycle_len(sub), -1)
    sdom = h.success_dom[idx]
    dfs = np.where(sdom > 0, (dom - sdom) % DAYS, -1)
    left = money.left(p.charge_day)[idx]  # balance seen at the failed attempt, through open banking
    ratio = np.where(ob, np.clip(left / p.amount[idx], -20, 20), -99)
    return np.column_stack(
        [k, dom, ds, cl, dfs, h.n_fail[idx], p.amount[idx], p.category[idx], np.full(len(idx), attempt), ratio, p.charge_day[idx]]
    ).astype(float)
