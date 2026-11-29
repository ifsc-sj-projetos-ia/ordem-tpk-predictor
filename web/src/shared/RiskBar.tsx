import { VERDICT_TICKS } from "./risk";

/** A thin bar from 0 to 100% with ticks at the verdict cut points; the fill is the probability. */
export function RiskBar({ value, low, high }: { value: number; low?: number; high?: number }) {
  const percent = Math.min(100, Math.max(0, value * 100));
  return (
    <div className="risk-bar" aria-hidden="true">
      <div className="risk-bar__fill" style={{ transform: `scaleX(${percent / 100})` }} />
      {low !== undefined && high !== undefined && (
        <div
          className="risk-bar__band"
          style={{ left: `${low * 100}%`, width: `${Math.max(0.5, (high - low) * 100)}%` }}
        />
      )}
      {VERDICT_TICKS.map((tick) => (
        <span key={tick} className="risk-bar__tick" style={{ left: `${tick}%` }} />
      ))}
    </div>
  );
}
