import { Section } from "../../components/States";
import { pct } from "../../lib/format";
import type { Snapshot } from "../../lib/types";
import styles from "./FailureHealth.module.css";

export function FailureHealth({ model }: { model: Snapshot["failure_model"] }) {
  const max = Math.max(model.failure_rate_after_drift, model.predicted_failure_rate_after_drift, model.failure_rate_before_drift) * 1.15;
  const at = (v: number) => `${(v / max) * 100}%`;
  const gap = model.failure_rate_after_drift / model.predicted_failure_rate_after_drift - 1;
  const rows = [
    { key: "before", label: "Before the squeeze", observed: model.failure_rate_before_drift, predicted: null as number | null },
    { key: "after", label: "After the squeeze", observed: model.failure_rate_after_drift, predicted: model.predicted_failure_rate_after_drift },
  ];
  return (
    <Section
      id="health"
      title="The failure model still ranks payers well, and still under-counts"
      lede={
        <>
          After the cost-of-living squeeze, the model's ranking holds (AUC {model.auc.toFixed(3)}) and its scores barely move (PSI {model.score_psi_after_drift.toFixed(2)},
          well under the usual 0.2 alert). It now predicts {pct(gap, 0)} fewer failures than happen, so the scorecard watches observed against predicted, not only
          drift.
        </>
      }
    >
      <figure className={styles.figure}>
        <div role="img" aria-label={`Failure rate before the squeeze ${pct(model.failure_rate_before_drift, 2)}; after, ${pct(model.failure_rate_after_drift, 2)} observed against ${pct(model.predicted_failure_rate_after_drift, 2)} predicted.`}>
          {rows.map((r) => (
            <div key={r.key} className={styles.row}>
              <span className={styles.label}>{r.label}</span>
              <span className={styles.track}>
                {r.predicted !== null ? <span className={styles.gap} style={{ left: at(r.predicted), width: `calc(${at(r.observed)} - ${at(r.predicted)})` }} /> : null}
                {r.predicted !== null ? (
                  <span className={styles.predicted} style={{ left: at(r.predicted) }}>
                    <span className={styles.tag}>Predicted {pct(r.predicted, 2)}</span>
                  </span>
                ) : null}
                <span className={styles.observed} style={{ left: at(r.observed) }}>
                  <span className={styles.tagBelow}>Observed {pct(r.observed, 2)}</span>
                </span>
              </span>
            </div>
          ))}
        </div>
        <figcaption className={styles.caption}>
          Share of collections that fail on the first attempt, with charge dates left where merchants set them. Calibration error across the scored months:{" "}
          {model.calibration_error.toFixed(3)}.
        </figcaption>
      </figure>
    </Section>
  );
}
