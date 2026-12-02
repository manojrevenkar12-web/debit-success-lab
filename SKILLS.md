# SKILLS.md

Repeatable tasks in this repository.

## Add a model to the registry
1. Add owner, purpose, objective, guardrails and retraining cadence to `config/registry.yaml`.
2. Add its checks to `src/debitlab/governance/scorecard.py` and a status test in `tests/test_fraud_and_scorecard.py`.

## Try a new retry policy
1. Add a `Design` to `DESIGNS` in `src/debitlab/lab/collections.py`; run `debitlab dev`.
2. Compare on net value per 10k collections and on cancellations, not only on recovered share.

## Re-tune fraud thresholds
`debitlab.models.fraud.tune` on a validation slice of mature labels only; check good payers lost per 1k against the guardrail.

## Monthly retrain (production)
Run the retrain pipeline with `Vertex.run_pipeline`, compare challenger and champion with the same report, shadow for a week,
canary on 10% of merchants, then promote. See `docs/manager/operating-model.md`.

## Refresh the README and dashboard after a held-out run
`debitlab report && debitlab snapshot`, then `cd ui && npm run build` and retake `docs/dashboard.png`.
