import { motion, type Variants } from "framer-motion";
import { EmptyState } from "../../components/States";
import { eur, pct } from "../../lib/format";
import type { Example } from "../../lib/types";
import styles from "./PayerMonth.module.css";

const W = 1000;
const H = 300;
const PAD = { l: 64, r: 24, t: 28, b: 36 };
// framer-motion types pathLength as a custom value on SVG paths; the runtime accepts plain numbers.
const DRAW = { hidden: { pathLength: 0 }, shown: { pathLength: 1 } } as unknown as Variants;

function ordinal(n: number) {
  const s = ["th", "st", "nd", "rd"];
  const v = n % 100;
  return n + (s[(v - 20) % 10] ?? s[v] ?? s[0]!);
}

export function PayerMonth({ example }: { example?: Example | null }) {
  if (!example || example.days.length < 2) {
    return <EmptyState title="No traced payer in this run">Run <code>debitlab snapshot</code> to pick a failed collection and trace it.</EmptyState>;
  }
  const e = example;
  const d0 = e.days[0]!;
  const d1 = e.days[e.days.length - 1]!;
  const lo = Math.min(0, ...e.balance_eur) * 1.12;
  const hi = Math.max(e.amount_eur, ...e.balance_eur) * 1.12;
  const x = (d: number) => PAD.l + ((d - d0) / (d1 - d0)) * (W - PAD.l - PAD.r);
  const y = (b: number) => PAD.t + ((hi - b) / (hi - lo)) * (H - PAD.t - PAD.b);
  const at = (d: number) => e.balance_eur[e.days.indexOf(d)] ?? 0;
  const path = e.days.map((d, i) => `${i ? "L" : "M"}${x(d).toFixed(1)},${y(e.balance_eur[i]!).toFixed(1)}`).join(" ");
  const short = e.days.filter((d) => at(d) < e.amount_eur);
  const payday = e.payday_offsets[0];
  const step = (x(d1) - x(d0)) / (d1 - d0);
  const ticks = [lo / 1.12, 0, hi / 1.12].map((v) => Math.round(v / 500) * 500).filter((v, i, a) => a.indexOf(v) === i);
  const summary = `Balance of one ${e.category} payer from 3 days before the charge to 14 days after. The ${eur(e.amount_eur, 2)} collection on the ${ordinal(e.charge_day)} fails; fixed retries on day ${e.fixed.map((f) => f.day).join(", ")} fail; payday lands on day ${payday}; the retry model chose day ${e.model.day} and it was ${e.model.paid ? "paid" : "not paid"}.`;

  return (
    <figure className={styles.figure}>
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={summary} className={styles.chart}>
        {short.map((d) => (
          <rect key={d} x={x(d) - step / 2} y={PAD.t} width={step} height={H - PAD.t - PAD.b} className={styles.short} />
        ))}
        {ticks.map((v) => (
          <g key={v}>
            <line x1={PAD.l} x2={W - PAD.r} y1={y(v)} y2={y(v)} className={v === 0 ? styles.zero : styles.grid} />
            <text x={PAD.l - 10} y={y(v) + 4} className={styles.axis} textAnchor="end">
              {eur(v)}
            </text>
          </g>
        ))}
        {e.days.map((d) =>
          d % 2 === 0 || d === e.model.day ? (
            <text key={d} x={x(d)} y={H - 10} className={styles.axis} textAnchor="middle">
              {d === 0 ? "charge" : d > 0 ? `+${d}` : d}
            </text>
          ) : null,
        )}
        {payday !== undefined ? (
          <g>
            <line x1={x(payday)} x2={x(payday)} y1={PAD.t - 8} y2={H - PAD.b} className={styles.payday} />
            <text x={x(payday) + 6} y={H - PAD.b - 8} className={styles.note}>
              Payday
            </text>
          </g>
        ) : null}
        <motion.path
          d={path}
          className={styles.balance}
          variants={DRAW}
          initial="hidden"
          animate="shown"
          transition={{ duration: 0.9, ease: [0.2, 0, 0, 1] }}
        />
        <g>
          <circle cx={x(0)} cy={y(at(0))} r={7} className={styles.fail} />
          <text x={x(0) + 12} y={y(at(0)) - 12} className={styles.note}>
            {eur(e.amount_eur, 2)} due, fails
          </text>
        </g>
        {e.fixed.map((f, i) => (
          <motion.g key={f.day} initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: 0.9 + i * 0.12, duration: 0.2 }}>
            <path
              d={`M${x(f.day) - 7},${y(at(f.day)) - 7} l14,14 m0,-14 l-14,14`}
              className={f.paid ? styles.fixedPaid : styles.fixed}
            />
            {i === 1 ? (
              <text x={x(f.day)} y={Math.min(...e.fixed.map((r) => y(at(r.day)))) - 22} className={styles.fixedLabel} textAnchor="middle">
                Fixed retries: {e.fixed.every((r) => !r.paid) ? "all fail" : `${e.fixed.filter((r) => r.paid).length} paid`}
              </text>
            ) : null}
          </motion.g>
        ))}
        <motion.g initial={{ opacity: 0, scale: 0.6 }} animate={{ opacity: 1, scale: 1 }} transition={{ delay: 1.35, duration: 0.25 }} style={{ transformOrigin: `${x(e.model.day)}px ${y(at(e.model.day))}px` }}>
          <circle cx={x(e.model.day)} cy={y(at(e.model.day))} r={9} className={styles.model} />
          <text x={x(e.model.day) + 16} y={y(at(e.model.day)) + 58} className={styles.modelLabel}>
            Retry model picks +{e.model.day}: {e.model.paid ? "paid" : "not paid"}
          </text>
        </motion.g>
      </svg>
      <ProbabilityStrip example={e} />
      <figcaption className={styles.caption}>
        Balance of one simulated {e.category} member before and after their collection on the {ordinal(e.charge_day)}. Shaded days: not enough money for
        the {eur(e.amount_eur, 2)} collection. The strip below shows the chance of success the retry model gave each day in the retry window.
      </figcaption>
    </figure>
  );
}

function ProbabilityStrip({ example: e }: { example: Example }) {
  const fixedDays = new Set(e.fixed.map((f) => f.day));
  return (
    <div className={styles.strip} role="table" aria-label="Retry model's chance of success for each day after the failed charge">
      <div role="rowgroup">
        <div role="row" className={styles.stripRow}>
          {e.model.probabilities.map((p, i) => {
            const day = i + 1;
            const chosen = day === e.model.day;
            return (
              <div
                role="cell"
                key={day}
                className={`${styles.cell} ${chosen ? styles.chosen : ""} ${fixedDays.has(day) ? styles.fixedDay : ""}`}
                title={`Day +${day}: ${pct(p, 1)} chance of success${fixedDays.has(day) ? "; a fixed retry day" : ""}`}
              >
                <span className={styles.plot}>
                  <span className={styles.bar} style={{ height: `${Math.max(p, 0.03) * 100}%` }} />
                </span>
                <span className={styles.day}>+{day}</span>
                <span className={styles.prob}>{p >= 0.995 ? ">99%" : pct(p, 0)}</span>
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
}
