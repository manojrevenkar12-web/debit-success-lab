import { ErrorState, Skeleton } from "./components/States";
import { MandateDecisions } from "./features/fraud/MandateDecisions";
import { FailureHealth } from "./features/health/FailureHealth";
import { PayerMonth } from "./features/payer/PayerMonth";
import { RetryDesigns } from "./features/retries/RetryDesigns";
import { Roadmap } from "./features/roadmap/Roadmap";
import { Scorecard } from "./features/scorecard/Scorecard";
import { num, pct } from "./lib/format";
import { useSnapshot } from "./lib/useSnapshot";
import styles from "./App.module.css";

export function App() {
  const load = useSnapshot();
  if (load.state === "loading") {
    return (
      <main className={styles.page}>
        <Skeleton lines={2} />
        <Skeleton tall />
        <Skeleton lines={4} />
      </main>
    );
  }
  if (load.state === "error") {
    return (
      <main className={styles.page}>
        <ErrorState message={load.message} onRetry={load.retry} />
      </main>
    );
  }
  const d = load.data;
  const fixed = d.collections.fixed_retries;
  const model = d.collections.retry_model;
  return (
    <main className={styles.page}>
      <header className={styles.hero}>
        <h1>Most failed Direct Debits are a timing problem</h1>
        <p className={styles.lede}>
          A payer short of money on collection day usually has it a few days later, after payday. Fixed retries guess; the retry model reads each payer's history and
          open-banking data, picks the day most likely to work, and stops when none will.
        </p>
        {fixed && model ? (
          <dl className={styles.shift}>
            <div>
              <dt>Failed money recovered</dt>
              <dd>
                <span className={styles.from}>{pct(fixed.recovered_share)}</span> <span aria-label="to">→</span> <strong>{pct(model.recovered_share)}</strong>
              </dd>
            </div>
            <div>
              <dt>Attempts per failure</dt>
              <dd>
                <span className={styles.from}>{fixed.attempts_per_failure.toFixed(2)}</span> <span aria-label="to">→</span> <strong>{model.attempts_per_failure.toFixed(2)}</strong>
              </dd>
            </div>
            <div>
              <dt>Mandates cancelled per 1k failures</dt>
              <dd>
                <span className={styles.from}>{num(fixed.cancellations_per_1k_failures)}</span> <span aria-label="to">→</span>{" "}
                <strong>{num(model.cancellations_per_1k_failures)}</strong>
              </dd>
            </div>
            <p className={styles.key}>
              <span className={styles.swatchQuo} aria-hidden="true" /> Fixed retries on day 3, 6 and 9 <span className={styles.swatchModel} aria-hidden="true" /> Retry model
            </p>
          </dl>
        ) : null}
        <PayerMonth example={d.example} />
      </header>
      <RetryDesigns collections={d.collections} />
      <FailureHealth model={d.failure_model} />
      <MandateDecisions fraud={d.fraud} model={d.fraud_model} />
      <Scorecard rows={d.scorecard ?? []} />
      <Roadmap />
      <footer className={styles.footer}>
        Held-out seeds {d.seeds.join(", ")}, run once, config {d.config_hash}: {num(d.payers)} simulated payers over {d.scored_months} scored months. Payers, balances,
        paydays, fraud, claim delays and prices are simulated so every design is scored against a known truth; the models, policies and thresholds are real code.
      </footer>
    </main>
  );
}
