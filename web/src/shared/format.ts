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

const decimal = new Intl.NumberFormat("pt-BR", { maximumFractionDigits: 1 });

/** A number with at most one decimal, comma-separated. `formatDecimal(4.685) === "4,7"` */
export function formatDecimal(value: number): string {
  return decimal.format(value);
}

/** A whole number with the Brazilian thousands dot. `formatCount(1000) === "1.000"` */
export function formatCount(value: number): string {
  return integer.format(value);
}

/** A 95% interval as "15–19%". */
export function formatInterval(low: number, high: number): string {
  const [from, to] = [Math.round(low * 100), Math.round(high * 100)];
  return from === to ? `${from}%` : `${from}–${to}%`;
}

/** A difference in percentage points, e.g. "4,1 p.p.". */
export function formatPoints(fraction: number): string {
  return `${(fraction * 100).toFixed(1).replace(".", ",")} p.p.`;
}
