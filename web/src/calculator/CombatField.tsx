import { useEffect, useMemo, useState } from "react";
import { cn } from "../shared/cn";
import { motionAllowed } from "./ModelThinking";

/** Pips in the field; each stands for one combat in a hundred. */
export const PIPS = 100;
/** How long the pips take to settle and the number to count up. */
export const SETTLE_MS = 1400;

export type Outcome = "tpk" | "death" | "safe";

/**
 * How many of `total` pips go to each outcome, by largest remainder so they always add up.
 * A TPK counts as a death too, so the dimmer red is P(any death) minus P(TPK).
 */
export function allocatePips(
  pTpk: number,
  pAnyDeath: number,
  total = PIPS,
): Record<Outcome, number> {
  const tpk = Math.min(1, Math.max(0, pTpk));
  const death = Math.min(1 - tpk, Math.max(0, pAnyDeath - tpk));
  const shares: [Outcome, number][] = [
    ["tpk", tpk * total],
    ["death", death * total],
    ["safe", (1 - tpk - death) * total],
  ];
  const counts = { tpk: 0, death: 0, safe: 0 };
  for (const [id, share] of shares) counts[id] = Math.floor(share);
  let left = total - counts.tpk - counts.death - counts.safe;
  for (const [id] of [...shares].sort((a, b) => (b[1] % 1) - (a[1] % 1))) {
    if (left-- <= 0) break;
    counts[id] += 1;
  }
  return counts;
}

/** A seeded shuffle (mulberry32 + Fisher-Yates), so a result always draws the same field. */
export function shuffled<T>(items: T[], seed: number): T[] {
  let state = seed >>> 0;
  const random = () => {
    state = (state + 0x6d2b79f5) >>> 0;
    let t = Math.imul(state ^ (state >>> 15), 1 | state);
    t ^= t + Math.imul(t ^ (t >>> 7), 61 | t);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
  const out = [...items];
  for (let i = out.length - 1; i > 0; i--) {
    const j = Math.floor(random() * (i + 1));
    [out[i], out[j]] = [out[j] as T, out[i] as T];
  }
  return out;
}

/** Each pip's outcome by position, and the order they settle in, both shuffled. */
export function drawField(pTpk: number, pAnyDeath: number) {
  const counts = allocatePips(pTpk, pAnyDeath);
  const outcomes = (Object.keys(counts) as Outcome[]).flatMap((id) =>
    Array<Outcome>(counts[id]).fill(id),
  );
  const seed = Math.round(pTpk * 1e6) * 31 + Math.round(pAnyDeath * 1e6);
  const indices = Array.from({ length: PIPS }, (_, i) => i);
  return { outcomes: shuffled(outcomes, seed), order: shuffled(indices, seed + 1) };
}

/** 0 to 1 over SETTLE_MS each time `key` changes to a new result; 1 at rest or with no key. */
export function useSettle(key: object | undefined): number {
  const [settle, setSettle] = useState({ key, progress: 1 });
  if (settle.key !== key) setSettle({ key, progress: key && motionAllowed() ? 0 : 1 });
  const running = settle.key === key && settle.progress < 1;
  useEffect(() => {
    if (!running) return;
    let frame = 0;
    const start = performance.now();
    const step = (now: number) => {
      // a frame is stamped with when it began, which can be before `start`
      const progress = Math.min(1, Math.max(0, now - start) / SETTLE_MS);
      setSettle({ key, progress });
      if (progress < 1) frame = requestAnimationFrame(step);
    };
    frame = requestAnimationFrame(step);
    return () => cancelAnimationFrame(frame);
  }, [key, running]);
  return settle.key === key ? settle.progress : 0;
}

const GOLDEN_ANGLE = Math.PI * (3 - Math.sqrt(5));
// A sunflower scatter in the ring's outer band, clear of the number in the middle.
const SPOTS = Array.from({ length: PIPS }, (_, i) => {
  const r = Math.sqrt(0.37 ** 2 + (0.47 ** 2 - 0.37 ** 2) * ((i + 0.5) / PIPS));
  const angle = i * GOLDEN_ANGLE;
  return { left: `${50 + 100 * r * Math.sin(angle)}%`, top: `${50 - 100 * r * Math.cos(angle)}%` };
});

const OUTCOME_CLASS: Record<Outcome, string> = {
  tpk: "bg-danger",
  death: "bg-danger/40",
  safe: "bg-line-strong",
};

/**
 * The combats as pips around the number: they flicker while combats are rolled (`rolling`),
 * and `settled` of them, in the field's shuffled order, show their real outcome.
 */
export function CombatField({
  field,
  settled,
  rolling,
}: {
  field?: { outcomes: Outcome[]; order: number[] };
  settled: number;
  rolling: boolean;
}) {
  const done = useMemo(() => {
    const set = new Set<number>();
    field?.order.slice(0, settled).forEach((i) => set.add(i));
    return set;
  }, [field, settled]);
  return (
    <span className="pointer-events-none absolute inset-0" aria-hidden="true">
      {SPOTS.map((spot, i) => {
        const outcome = done.has(i) ? field?.outcomes[i] : undefined;
        return (
          <span
            key={i}
            data-outcome={outcome}
            className={cn(
              "combat-pip absolute size-[3.2%] -translate-1/2 rounded-full transition-colors duration-200",
              outcome ? OUTCOME_CLASS[outcome] : "bg-line-strong opacity-50",
              (rolling || !outcome) && "animate-pip-roll motion-reduce:animate-none",
            )}
            style={{
              ...spot,
              // golden-ratio spread, so neighbours never flash together
              animationDelay: `${-((i * 0.618) % 1) * 700}ms`,
            }}
          />
        );
      })}
    </span>
  );
}
