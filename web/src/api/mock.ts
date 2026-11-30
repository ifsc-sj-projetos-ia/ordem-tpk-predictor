import { MOCK_CATALOG } from "./mockCatalog";
import {
  bookVerdict,
  hashText,
  mockAnyDeath,
  mockCasualties,
  mockFactors,
  mockTpk,
  seededRandom,
  wilson,
} from "./mockRisk";
import {
  MOCK_MODEL_REPORT,
  mockExplanation,
  mockHistograms,
  mockSweep,
  mockTrajectory,
  mockTreePaths,
} from "./mockModel";
import { encounterProblems, suggestedSheet } from "./mockRules";
import { CLASS_ORDER } from "../shared/labels";
import { verdictFor } from "../shared/risk";
import type {
  AgentSheet,
  Catalog,
  ClassId,
  Encounter,
  ModelReport,
  Notice,
  Prediction,
  Presets,
  RandomEncounter,
  RandomRequest,
  Simulation,
  SimulationRequest,
  Sweep,
  SweepRequest,
  TpkApi,
} from "./types";

const SIMULATE_DELAY_MS = 300;
const DISAGREEMENT = 0.1; // 10 p.p., the threshold docs/api.md gives for model_disagrees
const TRAINING_RATIO = 2.75; // the mock's edge of the training range, as in mockModel.ts
// The mock pretends the top tier has abilities the simulator only approximates.
const APPROXIMATED_VD = 120;

type Sleep = (ms: number, signal?: AbortSignal) => Promise<void>;

const realSleep: Sleep = (ms, signal) =>
  new Promise((resolve, reject) => {
    const timer = setTimeout(resolve, ms);
    signal?.addEventListener("abort", () => {
      clearTimeout(timer);
      reject(new DOMException("aborted", "AbortError"));
    });
  });

const canon = (name: string, cls: ClassId, id: string) => ({
  name,
  cls,
  portrait: `/art/agents/${id}.webp`,
});

// Five agents per class from configs/presets/parties.yaml, so a party of the largest size (5)
// always finds a distinct canon agent for each sheet.
const CANON = [
  canon("Joui Jouki", "combatant", "joui_jouki"),
  canon('Cesar "Kaiser" Cohen', "combatant", "cesar_cohen"),
  canon("Lírio Tellini", "combatant", "lirio_tellini"),
  canon("Boris Lukic", "combatant", "boris_lukic"),
  canon("Thiago Fritz", "combatant", "thiago_fritz"),
  canon("Arthur Cervero", "specialist", "arthur_cervero"),
  canon("Elizabeth Webber", "specialist", "elizabeth_webber"),
  canon("Rubens Naluti", "specialist", "rubens_naluti"),
  canon("Carina Leone", "specialist", "carina_leone"),
  canon("Erin Parker", "specialist", "erin_parker"),
  canon("Dante", "occultist", "dante"),
  canon("Damir Lukic", "occultist", "damir_lukic"),
  canon('Alexandre "Xande"', "occultist", "alexandre"),
  canon('Guilherme "Guizo" Santos', "occultist", "guilherme_santos"),
  canon("Daniel Hartmann", "occultist", "daniel_hartmann"),
];

/** Suggested sheets of `classes`, each named after a distinct canon agent of its class. */
const party = (classes: ClassId[], nex: number, random: () => number = () => 0): AgentSheet[] => {
  const free = [...CANON];
  return classes.map((cls) => {
    const fitting = free.filter((agent) => agent.cls === cls);
    const agent = fitting[Math.floor(random() * fitting.length)]!;
    free.splice(free.indexOf(agent), 1);
    return { ...suggestedSheet(cls, nex, agent.name), portrait: agent.portrait };
  });
};

const FULL_PARTY: ClassId[] = ["combatant", "specialist", "occultist", "combatant"];

/** The contract served from fixtures: same shapes as the API, plausible numbers, no backend. */
export class MockTpkApi implements TpkApi {
  readonly mocked = true;

  constructor(
    private readonly catalogFixture: Catalog = MOCK_CATALOG,
    private readonly sleep: Sleep = realSleep,
  ) {}

  async catalog(): Promise<Catalog> {
    return structuredClone(this.catalogFixture);
  }

  async suggestAgent(cls: ClassId, nex: number): Promise<AgentSheet> {
    return suggestedSheet(cls, nex);
  }

  async predict(encounter: Encounter): Promise<Prediction> {
    const catalog = this.catalogFixture;
    const problems = encounterProblems(encounter, catalog);
    if (problems.length) return { valid: false, problems };
    const book = bookVerdict(encounter, catalog);
    const tpk = mockTpk(encounter, catalog);
    return {
      valid: true,
      problems: [],
      book,
      model: {
        available: true,
        p_tpk: { value: tpk },
        p_any_death: { value: mockAnyDeath(encounter, catalog) },
        verdict: verdictFor(tpk),
        factors: mockFactors(encounter, catalog),
        ...mockExplanation(encounter, catalog),
        ood_score: book.ratio / TRAINING_RATIO,
        trajectory: mockTrajectory(tpk),
        tree_paths: mockTreePaths(encounter, catalog),
      },
      in_training_range: book.ratio <= TRAINING_RATIO,
      notices: notices(book.band, tpk, encounter, catalog),
    };
  }

  async simulate(request: SimulationRequest, signal?: AbortSignal): Promise<Simulation> {
    await this.sleep(SIMULATE_DELAY_MS, signal);
    const catalog = this.catalogFixture;
    const random = seededRandom(hashText(JSON.stringify(request)));
    const model = mockTpk(request, catalog);
    const shifted = clamp(model + (random() - 0.5) * 0.06);
    const shiftedDeath = Math.max(
      shifted,
      clamp(mockAnyDeath(request, catalog) + (random() - 0.5) * 0.06),
    );
    let tpks = 0;
    let deaths = 0;
    for (let i = 0; i < request.n; i++) {
      const roll = random();
      if (roll < shifted) tpks++;
      if (roll < shiftedDeath) deaths++;
    }
    const pTpk = wilson(tpks, request.n);
    return {
      n: request.n,
      elapsed_ms: Math.round(110 + random() * 150),
      p_tpk: pTpk,
      p_any_death: wilson(deaths, request.n),
      rounds: { median: 4, p10: 2, p90: 7 },
      model_disagrees: Math.abs(pTpk.value - model) > DISAGREEMENT,
      ...mockCasualties(random, request, catalog, shiftedDeath),
      ...mockHistograms(random, {
        n: request.n,
        tpk: tpks,
        deaths,
        partySize: request.party.length,
      }),
    };
  }

  async model(): Promise<ModelReport> {
    return structuredClone(MOCK_MODEL_REPORT);
  }

  async sweep(request: SweepRequest): Promise<Sweep> {
    return { points: mockSweep(request, this.catalogFixture) };
  }

  /** A party drawn at one NEX and threats, portraits first, filling about 0.5-1.5 x summed NEX. */
  async randomEncounter(request: RandomRequest = {}): Promise<RandomEncounter> {
    const { nex_levels, threats: all, limits } = this.catalogFixture;
    const random = seededRandom(request.seed ?? Math.floor(Math.random() * 2 ** 32));
    const pick = <T>(items: T[]) => items[Math.floor(random() * items.length)] as T;
    const [fewest, most] = limits.party_size;
    const nex = pick(nex_levels);
    const drawn =
      request.keep_party && request.party
        ? request.party
        : party(
            Array.from({ length: fewest + Math.floor(random() * (most - fewest + 1)) }, () =>
              pick(CLASS_ORDER),
            ),
            nex,
            random,
          );
    const pictured = all.filter((threat) => threat.portrait);
    const pool = pictured.length ? pictured : all;
    const cheapest = Math.min(...pool.map((threat) => threat.challenge_value));
    let budget = Math.max(cheapest, drawn.reduce((sum, a) => sum + a.nex, 0) * (0.5 + random()));
    const counts = new Map<string, number>();
    for (let n = 0; n < limits.max_threats; n++) {
      const fitting = pool.filter((threat) => threat.challenge_value <= budget);
      if (!fitting.length) break;
      const threat = pick(fitting);
      counts.set(threat.id, (counts.get(threat.id) ?? 0) + 1);
      budget -= threat.challenge_value;
    }
    const threats = [...counts].map(([id, count]) => ({ id, count }));
    const { party_tactics = 5, gm_tactics = 5, gm_mercy = 0.5 } = request;
    return { party: drawn, threats, surprise: "none", party_tactics, gm_tactics, gm_mercy };
  }

  async presets(): Promise<Presets> {
    return {
      parties: [
        {
          id: "starter_10",
          label: "Grupo iniciante, NEX 10",
          nex: 10,
          party: party(FULL_PARTY, 10),
        },
        {
          id: "veteran_35",
          label: "Grupo veterano, NEX 35",
          nex: 35,
          party: party(FULL_PARTY, 35, () => 0.99),
        },
      ],
      scenarios: [
        {
          id: "two_vd_20",
          label: "Duas ameaças VD 20",
          threats: [{ id: "generic_vd_20", count: 2 }],
        },
        {
          id: "one_vd_60",
          label: "Uma ameaça VD 60",
          threats: [{ id: "generic_vd_60", count: 1 }],
        },
      ],
    };
  }
}

function clamp(probability: number): number {
  return Math.min(1, Math.max(0, probability));
}

function notices(band: string, tpk: number, encounter: Encounter, catalog: Catalog): Notice[] {
  const list: Notice[] = [];
  if ((band === "easy" || band === "balanced" || band === "very_easy") && tpk >= 0.35)
    list.push({
      id: "book_disagrees",
      text: "O livro diz que é tranquilo, mas a simulação mostra risco alto.",
    });
  const approximated = catalog.threats.filter(
    (threat) =>
      threat.challenge_value > APPROXIMATED_VD &&
      encounter.threats.some((pick) => pick.id === threat.id),
  );
  if (approximated.length)
    list.push({
      id: "simulator_approximates",
      text: `Simulação e modelo aproximam as habilidades especiais de ${approximated.map((threat) => threat.label).join(", ")}.`,
    });
  return list;
}
