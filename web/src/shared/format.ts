// Brazilian number formatting for everything the game master reads.

const integer = new Intl.NumberFormat("pt-BR", { maximumFractionDigits: 0 });

/**
 * A probability as a whole percentage, with "<1" and ">99" at the ends so a near-certain
 * result never prints as 0% or 100%. `formatPercent(0.183) === "18%"`
 */
export function formatPercent(probability: number): string {
  const percent = probability * 100;
  if (percent > 0 && percent < 1) return "<1%";
  if (percent > 99 && percent < 100) return ">99%";
  return `${integer.format(Math.round(percent))}%`;
}

/** A whole number with the Brazilian thousands dot. `formatCount(1000) === "1.000"` */
export function formatCount(value: number): string {
  return integer.format(value);
}

/**
 * "x em 100 combates": the probability as a count out of 100, halves rounded up like the
 * backend's per_hundred (src/ordem_tpk/demo/messages.py). Never "0" or "100" for a chance that
 * is neither. `perHundred(0.125) === "13 em 100 combates"`
 */
export function perHundred(probability: number): string {
  const count = Math.floor(probability * 100 + 0.5);
  if (count === 0 && probability > 0) return "Menos de 1 em 100 combates";
  if (count === 100 && probability < 1) return "Mais de 99 em 100 combates";
  return `${count} em 100 combates`;
}

/** A 95% interval as "15–19%". */
export function formatInterval(low: number, high: number): string {
  const [from, to] = [Math.round(low * 100), Math.round(high * 100)];
  return from === to ? `${from}%` : `${from}–${to}%`;
}

/** Elapsed simulation time: milliseconds under a second, seconds with one decimal above. */
export function formatElapsed(ms: number): string {
  if (ms < 1000) return `${integer.format(Math.round(ms))} ms`;
  return `${(ms / 1000).toFixed(1).replace(".", ",")} s`;
}

/** A difference in percentage points, e.g. "4,1 p.p.". */
export function formatPoints(fraction: number): string {
  return `${(fraction * 100).toFixed(1).replace(".", ",")} p.p.`;
}
