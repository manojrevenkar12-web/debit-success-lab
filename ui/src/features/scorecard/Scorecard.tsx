import { EmptyState, Section } from "../../components/States";
import { MODEL_LABEL, checkText } from "../../lib/format";
import type { ScoreRow } from "../../lib/types";
import styles from "./Scorecard.module.css";

const STATUS: Record<ScoreRow["status"], { icon: string; text: string }> = {
  green: { icon: "✓", text: "On target" },
  amber: { icon: "!", text: "Guardrail missed" },
  red: { icon: "✕", text: "Objective missed" },
};

export function Scorecard({ rows }: { rows: ScoreRow[] }) {
  return (
    <Section
      id="scorecard"
      title="Who owns each model, and whether it met its targets"
      lede={
        <>
          Owners, objectives and guardrails live in <code>config/registry.yaml</code>. Every held-out run is checked against them, and the weekly model review
          starts from this table.
        </>
      }
    >
      {rows.length === 0 ? (
        <EmptyState title="No scorecard in this run">Add the models to <code>config/registry.yaml</code> and run <code>debitlab heldout</code>.</EmptyState>
      ) : (
        <ul className={styles.list}>
          {rows.map((r) => {
            const s = STATUS[r.status];
            return (
              <li key={r.model} className={`${styles.item} ${styles[r.status]}`}>
                <div className={styles.head}>
                  <h3>{MODEL_LABEL[r.model] ?? r.model}</h3>
                  <span className={styles.status}>
                    <span aria-hidden="true" className={styles.icon}>
                      {s.icon}
                    </span>
                    {s.text}
                  </span>
                </div>
                <p className={styles.purpose}>{r.purpose}</p>
                <dl className={styles.facts}>
                  <div>
                    <dt>Owner</dt>
                    <dd>{r.owner}</dd>
                  </div>
                  <div>
                    <dt>Retrained</dt>
                    <dd>{r.retrain}</dd>
                  </div>
                </dl>
                <table className={styles.checks}>
                  <caption className={styles.visuallyHidden}>Checks for {MODEL_LABEL[r.model] ?? r.model}</caption>
                  <tbody>
                    {[{ ...r.objective, role: "Objective" }, ...r.guardrails.map((g) => ({ ...g, role: "Guardrail" }))].map((c) => (
                      <tr key={c.name} className={c.ok ? undefined : styles.missed}>
                        <th scope="row">
                          <span className={styles.role}>{c.role}</span> {c.name}
                        </th>
                        <td>{checkText(c)}</td>
                        <td className={styles.ok}>{c.ok ? "met" : "missed"}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </li>
            );
          })}
        </ul>
      )}
    </Section>
  );
}
