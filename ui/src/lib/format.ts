import type { Check } from "./types";

export const pct = (x: number, d = 1) => `${(x * 100).toFixed(d)}%`;
export const num = (x: number, d = 0) => x.toLocaleString("en-GB", { minimumFractionDigits: d, maximumFractionDigits: d });
export const eur = (x: number, d = 0) => `${x < 0 ? "−" : ""}€${num(Math.abs(x), d)}`;
export const signedEur = (x: number) => (x > 0 ? `+${eur(x)}` : x < 0 ? eur(x) : "€0");
export const words = (s: string) => s.replace(/_/g, " ");

export const DESIGN_LABEL: Record<string, string> = {
  no_retries: "No retries",
  fixed_retries: "Fixed retries on day 3, 6 and 9",
  payday_rule: "Retry the day after a known payday",
  retry_model: "Retry model: best day per payer, or stop",
  retry_model_smart_charge: "Retry model + charge date moved for risky payers",
  no_open_banking: "Retry model without open-banking data",
  no_stop_rule: "Retry model that never stops early",
  trained_on_fixed_retries: "Retry model trained on fixed-day logs only",
};
export const ABLATIONS = new Set(["no_open_banking", "no_stop_rule", "trained_on_fixed_retries"]);

export const FRAUD_LABEL: Record<string, string> = {
  approve_all: "Approve every mandate",
  rules: "Rules: name mismatch, shared account, new email",
  "model_at_0.5": "Model, block above 0.5",
  no_step_up: "Model, cost-tuned block only",
  model_cost_thresholds: "Model, cost-tuned: approve, check or block",
  trained_on_unripe_labels: "Same, trained before claims arrived",
};

export const MODEL_LABEL: Record<string, string> = {
  failure_predictor: "Failure prediction",
  retry_timing: "Retry timing",
  payer_fraud: "Payer fraud",
};

export function checkText(c: Check): string {
  const big = c.limit >= 2;
  let dp = c.limit < 0.1 ? 3 : 2;
  if (c.value.toFixed(dp) === c.limit.toFixed(dp)) dp += 1;
  const f = (x: number) => (big ? num(x, x < 10 ? 1 : 0) : x.toFixed(dp));
  return `${f(c.value)} (${c.kind === "min" ? "at least" : "at most"} ${f(c.limit)})`;
}
