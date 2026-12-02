# AGENTS.md

Instructions for anyone (person or coding agent) changing this repository.

## Invariants

1. **Models see the platform's view, never the truth.** Features come from `src/debitlab/world/history.py` (payment history and
   consented open-banking data); `src/debitlab/world/payers.py` holds the truth and is only used to score outcomes.
2. **Decisions are priced.** Retry policy and fraud thresholds are chosen on euros (collected, attempt costs, lost payers,
   fraud losses), not on accuracy.
3. **Fraud models train only on labels older than the claim window.** Fresh mandates are not "good" just because no claim
   has arrived yet.
4. **Every model is in `config/registry.yaml`** with owner, objective, guardrails and retraining cadence; the scorecard checks
   each held-out run against it. Changing a target is a reviewed pull request.
5. **Every tunable lives in `config/`.** No magic numbers in code.
6. **Same luck for every design.** Randomness comes from `debitlab.core.rng.rng(*keys)` keyed by seed, purpose and month.
7. **Held-out seeds run once.** `debitlab heldout` refuses to run when `results/heldout.lock.json` exists; changing `config/`
   after the lock fails CI. Tune on dev seeds only.
8. **Reports are generated.** Never edit the README between the results markers or `ui/public/snapshot.json` by hand.
9. **Offline and online features agree.** `sql/retry_features.sql` mirrors `RETRY_FEATURES`; a test checks the column names.

## Commands

```bash
pip install -e ".[dev]"
ruff check src tests scripts && ruff format --check src tests scripts
mypy
pytest -q
debitlab dev | debitlab heldout | debitlab report | debitlab snapshot | debitlab serve
python scripts/lock.py --check
cd ui && npm ci && npm test && npm run build
terraform -chdir=infra/terraform fmt -check && terraform -chdir=infra/terraform init -backend=false && terraform -chdir=infra/terraform validate
```

## Conventions

- Python 3.12+, typed, `mypy` clean, `ruff` formatted (line length 140).
- New design or ablation: add it to `DESIGNS` in `src/debitlab/lab/collections.py`, label it in `src/debitlab/lab/report.py`,
  and assert in `tests/test_collections.py` the metric it should move.
- Clients take an `httpx` transport; tests use `httpx.MockTransport`; no test touches the network.
- UI: feature folders under `ui/src/features`, tokens in `ui/src/theme/theme.css`, loading, error and empty states on
  every view, Framer Motion for the one entrance and for changes the user causes; respect reduced motion.
