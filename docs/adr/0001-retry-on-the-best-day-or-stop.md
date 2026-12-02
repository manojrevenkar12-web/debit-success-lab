# 1. Retry on the best day for each payer, or stop

Status: accepted

## Context
Fixed retries on day 3, 6 and 9 recover about 70% of failed money but spend almost two attempts per failure, and
every failed attempt pushes some payers to cancel the mandate.

## Decision
Score every day in the 14-day window for the payer and retry on the most likely one; stop when no day reaches the
minimum success probability in `config/retry.yaml`.

## Consequences
Recovery rises to about 80% with about 1.2 attempts per failure and a third of the cancellations. The model needs
retry history spread over the window, so a small share of retries stays exploratory.
