# 2. Fraud thresholds come from what each mistake costs

Status: accepted

## Context
Blocking at a 0.5 score stops few frauds; rules stop more but turn away dozens of good payers per thousand.

## Decision
Three outcomes (approve, step up to an open-banking account check, block) with thresholds that minimise euros lost on
a validation slice: fraud losses plus indemnity fees, plus the value of good payers who walk away.

## Consequences
Net cost falls to about two thirds of approving everyone, with about one good payer lost per thousand. Thresholds are
re-tuned only on labels older than the claim window.
