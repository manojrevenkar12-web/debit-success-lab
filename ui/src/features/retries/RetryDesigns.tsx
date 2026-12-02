import { Bars, type Bar } from "../../components/Bars";
import { EmptyState, Section } from "../../components/States";
import { ABLATIONS, DESIGN_LABEL, num, pct, signedEur } from "../../lib/format";
import type { Collections } from "../../lib/types";
import styles from "./RetryDesigns.module.css";

const ORDER = ["no_retries", "fixed_retries", "payday_rule", "retry_model", "retry_model_smart_charge", "no_open_banking", "no_stop_rule", "trained_on_fixed_retries"];

export function RetryDesigns({ collections }: { collections: Record<string, Collections> }) {
  const base = collections.fixed_retries;
  const keys = ORDER.filter((k) => collections[k]);
  if (!base || keys.length < 2) {
    return (
      <Section id="retries" title="Every retry policy, on the same payers">
        <EmptyState title="No retry designs in this run">Run <code>debitlab heldout</code> to score the designs.</EmptyState>
      </Section>
    );
  }
  const net = (k: string) => collections[k]!.net_per_10k_collections - base.net_per_10k_collections;
  const values = keys.map(net);
  const rows: Bar[] = keys.map((k) => ({
    key: k,
    label: DESIGN_LABEL[k] ?? k,
    note: ABLATIONS.has(k) ? "Ablation" : k === "fixed_retries" ? "Today's common default" : undefined,
    value: net(k),
    tone: k === "retry_model" ? "model" : k === "fixed_retries" ? "status-quo" : "other",
    text: signedEur(net(k)),
  }));
  const m = collections.retry_model;
  return (
    <Section
      id="retries"
      title="Every retry policy, on the same payers"
      lede={
        m ? (
          <>
            {num(base.failures)} failed collections per design. Retrying on the payer's best day, and stopping when no day looks likely, recovers{" "}
            {pct(m.recovered_share)} of the failed money against {pct(base.recovered_share)} for fixed retries, with {m.attempts_per_failure.toFixed(2)} attempts per
            failure instead of {base.attempts_per_failure.toFixed(2)}.
          </>
        ) : undefined
      }
    >
      <Bars
        rows={rows}
        min={Math.min(0, ...values) * 1.05}
        max={Math.max(...values) * 1.05}
        caption="Net value against fixed retries, per 10,000 scheduled collections: money collected, minus €1.20 per failed attempt, minus six months of collections lost when a payer cancels after a failed attempt."
      />
      <div className={styles.scroll}>
        <table className={styles.table}>
          <caption className={styles.visuallyHidden}>Retry designs in numbers</caption>
          <thead>
            <tr>
              <th scope="col">Design</th>
              <th scope="col">First-attempt failures</th>
              <th scope="col">Failed money recovered</th>
              <th scope="col">Attempts per failure</th>
              <th scope="col">Mandates cancelled per 1k failures</th>
              <th scope="col">Collected of what was due</th>
            </tr>
          </thead>
          <tbody>
            {keys.map((k) => {
              const c = collections[k]!;
              return (
                <tr key={k} className={k === "retry_model" ? styles.pick : ABLATIONS.has(k) ? styles.ablation : undefined}>
                  <th scope="row">{DESIGN_LABEL[k] ?? k}</th>
                  <td>{pct(c.first_attempt_failure_rate, 2)}</td>
                  <td>{pct(c.recovered_share)}</td>
                  <td>{c.attempts_per_failure.toFixed(2)}</td>
                  <td>{num(c.cancellations_per_1k_failures)}</td>
                  <td>{pct(c.collected_share, 2)}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </Section>
  );
}
