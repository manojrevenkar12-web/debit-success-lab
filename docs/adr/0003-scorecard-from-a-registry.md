# 3. Every model has an owner, an objective and guardrails, checked on every run

Status: accepted

## Context
Models that move money drift quietly: after the cost-of-living squeeze the failure model kept its ranking quality but
under-predicted failures, and its score PSI stayed under the usual alert level.

## Decision
`config/registry.yaml` records owner, objective, guardrails and retraining cadence per model. The scorecard checks
every held-out run against it, and the weekly model review starts from it.

## Consequences
The failure model shows amber on the calibration gap, which a PSI-only alert would have missed. Changing a target is a
reviewed pull request, so agreements and monitoring cannot drift apart.
