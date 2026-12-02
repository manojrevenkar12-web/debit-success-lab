-- Retry candidate features for yesterday's failed collections, one row per (failure, candidate day).
-- BigQuery standard SQL; parameters: @run_date DATE, @window_days INT64.
-- Mirrors src/debitlab/world/history.py::retry_features so offline and online features agree.
WITH failures AS (
  SELECT
    c.collection_id,
    c.payer_id,
    c.merchant_category,
    c.amount_eur,
    c.charge_date,
    EXTRACT(DAY FROM c.charge_date) AS charge_dom
  FROM `payments.collections` AS c
  WHERE c.status = 'failed'
    AND c.failure_reason = 'insufficient_funds'
    AND c.charge_date = DATE_SUB(@run_date, INTERVAL 1 DAY)
),
history AS (
  SELECT
    payer_id,
    COUNTIF(status = 'failed') AS n_fail,
    -- typical day of month on which a retry has worked for this payer
    APPROX_QUANTILES(IF(is_retry AND status = 'paid', EXTRACT(DAY FROM charge_date), NULL), 2)[OFFSET(1)] AS success_dom
  FROM `payments.collections`
  WHERE charge_date >= DATE_SUB(@run_date, INTERVAL 365 DAY)
  GROUP BY payer_id
),
open_banking AS (
  -- latest consented view: last salary credit and the balance at the failed attempt
  SELECT payer_id, last_income_date, income_cycle_days, balance_at_failure_eur
  FROM `payments.open_banking_snapshots`
  QUALIFY ROW_NUMBER() OVER (PARTITION BY payer_id ORDER BY snapshot_ts DESC) = 1
),
candidates AS (
  SELECT f.*, k
  FROM failures AS f, UNNEST(GENERATE_ARRAY(1, @window_days)) AS k
)
SELECT
  c.collection_id,
  c.k,
  EXTRACT(DAY FROM DATE_ADD(c.charge_date, INTERVAL c.k DAY)) AS dom,
  IFNULL(MOD(DATE_DIFF(DATE_ADD(c.charge_date, INTERVAL c.k DAY), ob.last_income_date, DAY), ob.income_cycle_days), -1)
    AS ob_days_since_payday,
  IFNULL(ob.income_cycle_days, -1) AS ob_cycle_len,
  IF(h.success_dom IS NULL, -1,
     MOD(EXTRACT(DAY FROM DATE_ADD(c.charge_date, INTERVAL c.k DAY)) - h.success_dom + 30, 30)) AS days_from_success_dom,
  IFNULL(h.n_fail, 0) AS n_fail,
  c.amount_eur AS amount,
  c.merchant_category AS category,
  IFNULL(SAFE_DIVIDE(ob.balance_at_failure_eur, c.amount_eur), -99) AS ob_left_ratio,
  c.charge_dom
FROM candidates AS c
LEFT JOIN history AS h USING (payer_id)
LEFT JOIN open_banking AS ob USING (payer_id)
