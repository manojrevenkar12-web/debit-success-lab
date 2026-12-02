export type Collections = {
  scheduled: number;
  collected_share: number;
  failures: number;
  first_attempt_failure_rate: number;
  recovered_share: number;
  attempts_per_failure: number;
  failed_attempts_per_failure: number;
  cancellations_per_1k_failures: number;
  net_per_10k_collections: number;
  attempt_cost_eur: number;
  lost_value_eur: number;
  recovered_eur: number;
};

export type FraudRow = {
  fraud_caught_share: number;
  fraud_eur_lost_per_1k: number;
  good_payers_lost_per_1k: number;
  net_cost_per_1k_mandates: number;
  stepped_up_share: number;
  blocked_share: number;
};

export type Check = { name: string; value: number; limit: number; kind: "min" | "max"; ok: boolean };

export type ScoreRow = {
  model: string;
  owner: string;
  purpose: string;
  retrain: string;
  status: "green" | "amber" | "red";
  objective: Check;
  guardrails: Check[];
};

export type Example = {
  category: string;
  amount_eur: number;
  charge_day: number;
  days: number[];
  balance_eur: number[];
  payday_offsets: number[];
  fixed: { day: number; paid: boolean }[];
  model: { day: number; paid: boolean; probabilities: number[] };
};

export type Snapshot = {
  split: string;
  seeds: number[];
  config_hash: string;
  payers: number;
  scored_months: number;
  collections: Record<string, Collections>;
  failure_model: {
    auc: number;
    calibration_error: number;
    failure_rate_before_drift: number;
    failure_rate_after_drift: number;
    predicted_failure_rate_after_drift: number;
    score_psi_after_drift: number;
  };
  fraud: Record<string, FraudRow>;
  fraud_model: { auc: number; test_mandates: number; test_fraud: number; thresholds: { step_up: number; block: number } };
  scorecard: ScoreRow[];
  example?: Example | null;
};
