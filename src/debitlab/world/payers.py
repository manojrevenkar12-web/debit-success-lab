"""Payers and their hidden money truth.

Each payer is paid monthly on a fixed day or every 14 days, keeps a buffer, spends through the cycle, and gets a
random shock each month. A collection on day d succeeds if what is left on that day covers the amount. Designs
never see this truth; they see the payment history, and for payers who consented, an open-banking view."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from debitlab.core.rng import rng
from debitlab.core.settings import settings

DAYS = 30  # a month, for simplicity
CATEGORIES = ["gym", "saas", "utility", "insurance", "charity"]


@dataclass
class Payers:
    n: int
    payday: np.ndarray  # day of month (1..30); for biweekly payers the first payday in month 0
    biweekly: np.ndarray
    income: np.ndarray  # per pay cycle
    buffer: np.ndarray  # share of cycle income left at payday
    spend: np.ndarray  # share of cycle income spent over the cycle
    category: np.ndarray  # merchant category index
    amount: np.ndarray  # monthly collection amount
    charge_day: np.ndarray  # the merchant's collection day
    open_banking: np.ndarray


def build(seed: int) -> Payers:
    w = settings().world
    g = rng(seed, "payers")
    n = int(w["payers_per_seed"])
    days = np.array(list(w["paydays"]), dtype=int)
    p = np.array(list(w["paydays"].values()), dtype=float)
    payday = g.choice(days, size=n, p=p / p.sum())
    biweekly = g.random(n) < w["biweekly_share"]
    payday = np.where(biweekly, g.integers(1, 15, n), payday)
    monthly_income = g.lognormal(np.log(w["income_eur"]["median"]), w["income_eur"]["sigma"], n)
    income = np.where(biweekly, monthly_income / 2, monthly_income)
    buffer = g.beta(w["buffer"]["alpha"], w["buffer"]["beta"], n)
    spend = g.uniform(w["spend_share"]["low"], w["spend_share"]["high"], n)
    m = w["merchants"]
    share = np.array([m[c][0] for c in CATEGORIES])
    category = g.choice(len(CATEGORIES), size=n, p=share / share.sum())
    med = np.array([m[c][1] for c in CATEGORIES], dtype=float)[category]
    amount = np.round(med * g.lognormal(0, 0.35, n), 2)
    charge_day = g.choice(np.array(w["collection_days"]), size=n)
    ob = g.random(n) < w["open_banking_share"]
    return Payers(n, payday, biweekly, income, buffer, spend, category, amount, charge_day, ob)


def days_since_payday(p: Payers, month: int, day: np.ndarray | int) -> np.ndarray:
    """Days since the last payday (0 on payday), and the cycle length, for each payer."""
    d = np.asarray(day) + month * DAYS
    monthly = (np.asarray(day) - p.payday) % DAYS
    bi = (d - p.payday) % 14
    return np.where(p.biweekly, bi, monthly)


def cycle_len(p: Payers) -> np.ndarray:
    return np.where(p.biweekly, 14, DAYS)


class Money:
    """What each payer has left on each day of a month (truth), with shared luck for every design."""

    def __init__(self, p: Payers, seed: int, month: int) -> None:
        w = settings().world
        g = rng(seed, "money", month)
        sd = w["shock_sd"] + (w["drift"]["extra_shock_sd"] if month >= w["drift"]["from_month"] else 0.0)
        self.p = p
        self.month = month
        self.shock = np.abs(g.normal(0, sd, p.n)) * p.income
        self.daily = g.normal(0, 0.012, (p.n, DAYS + 16)) * p.income[:, None]  # timing of other spending
        self.closed = g.random(p.n) < w["account_closed_monthly"]
        bs = w["big_shock"]
        self.big = np.where(g.random(p.n) < bs["monthly"], g.uniform(float(bs["size"][0]), float(bs["size"][1]), p.n) * p.income, 0.0)
        self.big_day = g.integers(1, DAYS + 1, p.n)

    def left(self, day: np.ndarray) -> np.ndarray:
        """Money left on `day` (1..44, days past 30 run into next month's cycle) for every payer."""
        p = self.p
        day = np.asarray(day)
        ds = days_since_payday(p, self.month, ((day - 1) % DAYS) + 1)
        frac = ds / cycle_len(p)
        left = p.income * (p.buffer + 1 - p.spend * frac) - self.shock * np.minimum(1, frac * 2)
        # a big shock bites from its day until the next payday
        ds_big = days_since_payday(p, self.month, self.big_day)
        hit = (day >= self.big_day) & (ds >= ds_big)
        left = left - np.where(hit, self.big, 0.0)
        idx = np.clip(day, 1, DAYS + 15)
        return left + self.daily[np.arange(p.n), idx]

    def succeeds(self, day: np.ndarray, who: np.ndarray | None = None) -> np.ndarray:
        ok = (self.left(day) >= self.p.amount) & ~self.closed
        return ok if who is None else ok & who
