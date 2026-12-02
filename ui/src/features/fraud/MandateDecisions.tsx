import { Bars, type Bar } from "../../components/Bars";
import { EmptyState, Section } from "../../components/States";
import { FRAUD_LABEL, eur, num, pct } from "../../lib/format";
import type { Snapshot } from "../../lib/types";
import styles from "./MandateDecisions.module.css";

const ORDER = ["approve_all", "rules", "model_at_0.5", "no_step_up", "model_cost_thresholds", "trained_on_unripe_labels"];

export function MandateDecisions({ fraud, model }: { fraud: Snapshot["fraud"]; model: Snapshot["fraud_model"] }) {
  const keys = ORDER.filter((k) => fraud[k]);
  const all = fraud.approve_all;
  if (!all || keys.length < 2) {
    return (
      <Section id="fraud" title="New mandates: approve, check or block">
        <EmptyState title="No fraud decisions in this run">Run <code>debitlab heldout</code> to score the mandate decisions.</EmptyState>
      </Section>
    );
  }
  const max = all.net_cost_per_1k_mandates * 1.25;
  const rows: Bar[] = keys.map((k) => {
    const f = fraud[k]!;
    return {
      key: k,
      label: FRAUD_LABEL[k] ?? k,
      note: k === "approve_all" ? "Reference" : k === "trained_on_unripe_labels" ? "Ablation" : undefined,
      value: f.net_cost_per_1k_mandates,
      tone: k === "model_cost_thresholds" ? "model" : k === "approve_all" ? "status-quo" : "other",
      text: eur(f.net_cost_per_1k_mandates),
    };
  });
  const best = fraud.model_cost_thresholds;
  const rules = fraud.rules;
  return (
    <Section
      id="fraud"
      title="New mandates: approve, check or block"
      lede={
        best && rules ? (
          <>
            {num(model.test_mandates)} mandates after the training cutoff, {num(model.test_fraud)} of them fraudulent. Thresholds priced in euros stop {pct(best.fraud_caught_share, 0)}{" "}
            of fraud and turn away {best.good_payers_lost_per_1k.toFixed(1)} good payers per thousand; rules stop {pct(rules.fraud_caught_share, 0)} and turn away{" "}
            {num(rules.good_payers_lost_per_1k)}.
          </>
        ) : undefined
      }
    >
      <Bars rows={rows} max={max} caption={`Net cost per 1,000 mandates: fraud losses and indemnity fees, plus the value of good payers who walk away. Bars past ${eur(max)} are cut.`} />
      <div className={styles.scroll}>
        <table className={styles.table}>
          <caption className={styles.visuallyHidden}>Mandate decisions in numbers</caption>
          <thead>
            <tr>
              <th scope="col">Decision</th>
              <th scope="col">Fraud stopped</th>
              <th scope="col">Good payers lost per 1k</th>
              <th scope="col">Sent to account check</th>
              <th scope="col">Blocked</th>
            </tr>
          </thead>
          <tbody>
            {keys.map((k) => {
              const f = fraud[k]!;
              return (
                <tr key={k} className={k === "model_cost_thresholds" ? styles.pick : undefined}>
                  <th scope="row">{FRAUD_LABEL[k] ?? k}</th>
                  <td>{pct(f.fraud_caught_share, 0)}</td>
                  <td>{f.good_payers_lost_per_1k.toFixed(1)}</td>
                  <td>{pct(f.stepped_up_share)}</td>
                  <td>{pct(f.blocked_share)}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </Section>
  );
}
