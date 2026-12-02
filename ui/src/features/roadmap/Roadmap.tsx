import { Section } from "../../components/States";
import styles from "./Roadmap.module.css";

export type Bet = { quarter: string; title: string; why: string };

export const BETS: Bet[] = [
  { quarter: "Q1", title: "Recalibrate the failure model monthly; alert on the calibration gap", why: "Ranking held after the squeeze, calibration did not, and PSI stayed quiet." },
  { quarter: "Q1", title: "Grow open-banking consent where retries fail most", why: "Without open-banking data the retry model makes more attempts and recovers less." },
  { quarter: "Q1", title: "Keep a 5% exploration budget in retry timing", why: "Trained only on fixed-day logs, the model recovers less; it needs retries on other days to keep learning." },
  { quarter: "Q2", title: "Roll out the fraud account check (step-up)", why: "Priced thresholds with a check beat blocking at 0.5 and lose far fewer good payers than rules." },
  { quarter: "Q2", title: "Offer charge-date moves for fewer failure notices, not for money", why: "They cut first-attempt failures by about a quarter but add nothing once retries are model-driven." },
  { quarter: "Q2", title: "Measure cancellations after failed attempts", why: "Much of the retry model's value rests on that rate; replace the assumption with a measurement." },
];

export function Roadmap({ bets = BETS }: { bets?: Bet[] }) {
  return (
    <Section id="roadmap" title="What the team does next" lede={<>Each bet comes from a result above. The full plan and operating model are in <code>docs/manager/</code>.</>}>
      <ol className={styles.list}>
        {bets.map((b) => (
          <li key={b.title} className={styles.item}>
            <span className={styles.quarter}>{b.quarter}</span>
            <div>
              <h3>{b.title}</h3>
              <p>{b.why}</p>
            </div>
          </li>
        ))}
      </ol>
    </Section>
  );
}
