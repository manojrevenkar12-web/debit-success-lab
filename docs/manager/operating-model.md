# Operating model: Payment Intelligence data science

How the team that owns these three models works. It is written for a team of about six data scientists in two squads,
working with the software engineers, product managers and designers of each squad.

## Ownership

| Model | Squad | Owner | Decides | Consulted |
|---|---|---|---|---|
| Retry timing | Payment success | DS lead | release, thresholds, exploration budget | Product (merchant settings), Payments engineering |
| Failure prediction | Payment success | DS lead | release, recalibration | Product, Merchant success |
| Payer fraud | Protect | Senior DS | thresholds and step-up policy | Risk and Compliance, Payments engineering |

Objectives and guardrails live in `config/registry.yaml`. A change to them is a pull request reviewed by the owner and
the product manager, so the scorecard and the agreement stay the same thing.

## Cadence

- **Weekly model review (30 min):** the scorecard, open alerts, decisions taken since last week. Red means the owner
  presents a plan; amber means the owner says when it will be fixed.
- **Monthly retrain review:** retrain on the last month, compare challenger and champion on held-out months with the
  same report this repository generates, ship only if the objective improves and no guardrail breaks.
- **Quarterly roadmap:** results first, then bets. See `roadmap.md`.
- **Fraud thresholds:** re-tuned fortnightly on labels older than the claim window, never on fresh ones.

## Releases

1. Offline: held-out months, same luck as the champion, report attached to the pull request.
2. Shadow for a week: the challenger scores live traffic, decisions are logged in BigQuery but not acted on.
3. Canary on 10% of merchants, guardrails watched daily; rollback is a config change.

## People

- Every data scientist owns a model or a clear part of one, and presents it at the weekly review in turn.
- Growth plans are set twice a year against the ladder; production ownership counts as much as modelling depth.
- Hiring: a take-home built on this repository's simulated world, scored on the held-out run, followed by a
  conversation about trade-offs, not trivia.
