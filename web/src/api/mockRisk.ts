import type {
  BalanceBand,
  BookVerdict,
  Catalog,
  Encounter,
  Factor,
  Probability,
  Simulation,
} from "./types";

// Plausible, monotone stand-ins for the model so the mocked UI behaves like the real one:
// more VD per NEX, higher NEX (ADR 0005: agents fall behind as NEX grows) and fewer agents all
// raise the risk. Not the model; never shown without the "dados de exemplo" badge.

const BAND_LABELS: Record<BalanceBand, string> = {
  very_easy: "Muito fácil",
  easy: "Fácil",
  balanced: "Equilibrado",
  hard: "Difícil",
  very_hard: "Muito difícil",
};

const sigmoid = (x: number) => 1 / (1 + Math.exp(-x));

export function vdSum(encounter: Encounter, catalog: Catalog): number {
  return encounter.threats.reduce((sum, pick) => {
    const threat = catalog.threats.find((t) => t.id === pick.id);
    return sum + (threat ? threat.challenge_value * pick.count : 0);
  }, 0);
}

export function nexSum(encounter: Encounter): number {
  return encounter.party.reduce((sum, agent) => sum + agent.nex, 0);
}

function bandFor(ratio: number, balance: Catalog["balance"]): BalanceBand {
  // Halfway points between the rulebook's three reference ratios (p. 177).
  if (ratio < balance.easy * 0.75) return "very_easy";
  if (ratio < (balance.easy + balance.balanced) / 2) return "easy";
  if (ratio < (balance.balanced + balance.hard) / 2) return "balanced";
  if (ratio < balance.hard * 1.25) return "hard";
  return "very_hard";
}

export function bookVerdict(encounter: Encounter, catalog: Catalog): BookVerdict {
  const vd = vdSum(encounter, catalog);
  const nex = nexSum(encounter);
  const ratio = nex > 0 ? vd / nex : 0;
  const band = bandFor(ratio, catalog.balance);
  return { vd_sum: vd, nex_sum: nex, ratio, band, label: BAND_LABELS[band] };
}

function pressure(encounter: Encounter, catalog: Catalog): number {
  const { ratio } = bookVerdict(encounter, catalog);
  const meanNex = encounter.party.length ? nexSum(encounter) / encounter.party.length : 0;
  const armored = encounter.party.filter((agent) => agent.protection !== undefined).length;
  const armorShare = encounter.party.length ? armored / encounter.party.length : 0;
  const smallParty = Math.max(0, 3 - encounter.party.length) * 0.25;
  // A sharper table lowers the risk more than a sharper GM raises it (reports/policy_sensitivity);
  // a GM at λ 0 counts as λ 1, and mercy lowers it (docs/adr/0019).
  const tactics =
    0.15 * Math.log(Math.max(encounter.gm_tactics ?? 5, 1) / 5) -
    0.3 * Math.log((encounter.party_tactics ?? 5) / 5) -
    0.3 * ((encounter.gm_mercy ?? 0.5) - 0.5);
  return ratio * (1 + meanNex / 40) + smallParty - armorShare * 0.15 + tactics;
}

export function mockTpk(encounter: Encounter, catalog: Catalog): number {
  return sigmoid(4.5 * (pressure(encounter, catalog) - 1.6));
}

export function mockAnyDeath(encounter: Encounter, catalog: Catalog): number {
  const tpk = mockTpk(encounter, catalog);
  return Math.max(tpk, sigmoid(4.5 * (pressure(encounter, catalog) - 1.0)));
}

export function mockFactors(encounter: Encounter, catalog: Catalog): Factor[] {
  const { ratio } = bookVerdict(encounter, catalog);
  const factors: Factor[] = [];
  if (ratio >= 1)
    factors.push({ text: "A soma de VD passa a soma de NEX do grupo.", direction: "up" });
  else factors.push({ text: "A soma de VD fica abaixo da soma de NEX.", direction: "down" });
  const meanNex = encounter.party.length ? nexSum(encounter) / encounter.party.length : 0;
  if (meanNex >= 25)
    factors.push({ text: "Sem rituais e poderes, NEX alto rende menos aqui.", direction: "up" });
  if (encounter.party.length <= 2)
    factors.push({ text: "Grupo pequeno: cada agente recebe mais ataques.", direction: "up" });
  if (encounter.party.some((agent) => agent.protection !== undefined))
    factors.push({ text: "Proteção faz parte dos ataques errar.", direction: "down" });
  return factors.slice(0, 3);
}

/** Wilson score interval at 95%, the same interval the backend reports. */
export function wilson(successes: number, n: number): Probability {
  const z = 1.96;
  const p = successes / n;
  const denominator = 1 + (z * z) / n;
  const centre = (p + (z * z) / (2 * n)) / denominator;
  const margin = (z * Math.sqrt((p * (1 - p)) / n + (z * z) / (4 * n * n))) / denominator;
  return { value: p, low: Math.max(0, centre - margin), high: Math.min(1, centre + margin) };
}

/** Small deterministic PRNG (mulberry32), so a mocked simulation repeats for the same seed. */
export function seededRandom(seed: number): () => number {
  let state = seed >>> 0;
  return () => {
    state = (state + 0x6d2b79f5) >>> 0;
    let t = state;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

export function hashText(text: string): number {
  let hash = 2166136261;
  for (let i = 0; i < text.length; i++) hash = Math.imul(hash ^ text.charCodeAt(i), 16777619);
  return hash >>> 0;
}

/**
 * Who falls and what hurts, for the mocked simulation: each agent's risk spread around the
 * party's death rate, and each threat's damage share in proportion to its VD.
 */
export function mockCasualties(
  random: () => number,
  encounter: Encounter,
  catalog: Catalog,
  death: number,
): Pick<Simulation, "agents" | "threats"> {
  const vd = vdSum(encounter, catalog) || 1;
  return {
    agents: encounter.party.map((agent, index) => {
      const down = Math.min(1, death * (0.6 + random()));
      return { index, name: agent.name, p_down: down, p_dead: down * random() * 0.5 };
    }),
    threats: encounter.threats.map((pick) => ({
      id: pick.id,
      damage_share:
        ((catalog.threats.find((t) => t.id === pick.id)?.challenge_value ?? 0) * pick.count) / vd,
    })),
  };
}
