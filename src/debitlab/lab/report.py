"""Writes the held-out results into the README between the results markers. Numbers are never typed by hand."""

from __future__ import annotations

from typing import Any

from debitlab.core.settings import ROOT, settings

RETRY = {
    "no_retries": "No retries",
    "fixed_retries": "Fixed retries on day 3, 6 and 9 (common default)",
    "payday_rule": "Rule: retry the day after a known payday",
    "retry_model": "**Retry model: best day per payer, stops when hopeless**",
    "retry_model_smart_charge": "Retry model + charge date moved for high-risk payers",
    "no_open_banking": "Retry model without open-banking features",
    "no_stop_rule": "Retry model that never stops early",
    "trained_on_fixed_retries": "Retry model trained only on fixed-day retry logs",
}
FRAUD = {
    "approve_all": "Approve every mandate",
    "rules": "Rules: name mismatch, shared account or new email blocks",
    "model_at_0.5": "Model, block above 0.5",
    "no_step_up": "Model, cost-tuned block threshold, no step-up",
    "model_cost_thresholds": "**Model, cost-tuned: approve, step up (account check) or block**",
    "trained_on_unripe_labels": "Same, trained on labels before claims had arrived",
}
START, END = "<!-- results:start -->", "<!-- results:end -->"
DOT = {"green": "🟢", "amber": "🟠", "red": "🔴"}


def pct(x: float, d: int = 1) -> str:
    return f"{x * 100:.{d}f}%"


def eur(x: float) -> str:
    return f"€{x:,.0f}"


def render(r: dict[str, Any]) -> str:
    c = r["collections"]
    base = c["fixed_retries"]
    m = c["retry_model"]
    s = settings()
    scale = 10_000 / max(m["scheduled"], 1)
    d_rec = (m["recovered_eur"] - base["recovered_eur"]) * scale
    d_cost = (base["attempt_cost_eur"] - m["attempt_cost_eur"]) * scale
    d_lost = (base["lost_value_eur"] - m["lost_value_eur"]) * scale
    out = [
        f"Held-out seeds {', '.join(map(str, r['seeds']))}, run once (config `{r['config_hash']}`): **{r['payers']:,} simulated payers**, "
        f"{r['scored_months']} scored months after {s.world['history_months']} months of history, {c['retry_model']['scheduled']:,.0f} scheduled "
        f"collections and {c['retry_model']['failures']:,.0f} failed ones per design. Same payers and same luck for every design; a cost-of-living "
        f"squeeze hits from month {s.world['drift']['from_month'] + 1}.",
        "",
        "**Failed collections: retry or not, and when**",
        "",
        "| Design | First-attempt failures | Collected of what was due | Failed money recovered | Attempts per failure | Failed retries per failure | Mandates cancelled per 1k failures | Net vs fixed retries, per 10k collections |",
        "|---|--:|--:|--:|--:|--:|--:|--:|",
    ]
    for k, lab in RETRY.items():
        x = c[k]
        if k == "no_open_banking":
            out.append("| *Ablations* | | | | | | | |")
        delta = x["net_per_10k_collections"] - base["net_per_10k_collections"]
        out.append(
            f"| {lab} | {pct(x['first_attempt_failure_rate'], 2)} | {pct(x['collected_share'], 2)} | {pct(x['recovered_share'])} | "
            f"{x['attempts_per_failure']:.2f} | {x['failed_attempts_per_failure']:.2f} | {x['cancellations_per_1k_failures']:.0f} | {eur(delta)} |"
        )
    out += [
        "",
        f"Net value counts money collected, minus €{s.retry['failed_attempt_cost_eur']:.2f} per failed attempt, minus "
        f"{s.retry['cancel_value_months']} months of collections lost when a payer cancels after a failed attempt. Per 10,000 collections, "
        f"against fixed retries, the retry model recovers {eur(d_rec)} more, saves {eur(d_cost)} in failed-attempt costs, and keeps "
        f"{eur(d_lost)} of future collections from payers who would have cancelled. The last part rests on the cancellation assumption.",
        "",
    ]
    fm = r["failure_model"]
    out += [
        "**Failure model health** (fixed charge dates, scored months)",
        "",
        "| AUC | Calibration error | Failure rate before the squeeze | after | Model's predicted rate after | Score drift (PSI) after |",
        "|--:|--:|--:|--:|--:|--:|",
        f"| {fm['auc']:.3f} | {fm['calibration_error']:.3f} | {pct(fm['failure_rate_before_drift'], 2)} | {pct(fm['failure_rate_after_drift'], 2)} | "
        f"{pct(fm['predicted_failure_rate_after_drift'], 2)} | {fm['score_psi_after_drift']:.2f} |",
        "",
        "The model still ranks payers well after the squeeze, and its scores barely drift, so a PSI alert alone stays quiet. What breaks is "
        "calibration: it predicts fewer failures than happen. The scorecard watches the gap between observed and predicted rates for that reason.",
        "",
    ]
    fr = r["fraud"]
    fmod = r["fraud_model"]
    out += [
        f"**New mandates: approve, step up or block** ({fmod['test_mandates']:,} mandates after the training cutoff, {fmod['test_fraud']} fraudulent; "
        f"model AUC {fmod['auc']:.3f}; labels arrive {s.fraud['label_delay_days'][0]}–{s.fraud['label_delay_days'][1]} days late as indemnity claims)",
        "",
        "| Decision | Fraud stopped | Fraud € lost per 1k mandates | Good payers lost per 1k | Net cost per 1k mandates | Stepped up | Blocked |",
        "|---|--:|--:|--:|--:|--:|--:|",
    ]
    for k, lab in FRAUD.items():
        x = fr[k]
        out.append(
            f"| {lab} | {pct(x['fraud_caught_share'], 0)} | {eur(x['fraud_eur_lost_per_1k'])} | {x['good_payers_lost_per_1k']:.1f} | "
            f"{eur(x['net_cost_per_1k_mandates'])} | {pct(x['stepped_up_share'])} | {pct(x['blocked_share'])} |"
        )
    out += [
        "",
        "**Scorecard** (targets and guardrails from `config/registry.yaml`)",
        "",
        "| Model | Owner | Status | Objective | Guardrails missed |",
        "|---|---|---|---|---|",
    ]
    for row in r["scorecard"]:
        o = row["objective"]
        missed = [f"{g['name']}: {g['value']:.3f} vs {g['limit']}" for g in row["guardrails"] if not g["ok"]] or ["none"]
        out.append(
            f"| {row['model'].replace('_', ' ')} | {row['owner']} | {DOT[row['status']]} {row['status']} | {o['name']} {o['value']:.3f} "
            f"({'≥' if o['kind'] == 'min' else '≤'} {o['limit']}) | {'; '.join(missed)} |"
        )
    return "\n".join(out)


def write_readme(r: dict[str, Any]) -> None:
    path = ROOT / "README.md"
    text = path.read_text()
    i, j = text.index(START) + len(START), text.index(END)
    path.write_text(text[:i] + "\n" + render(r) + "\n" + text[j:])
