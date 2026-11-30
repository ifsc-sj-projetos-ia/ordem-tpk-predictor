import { MOCK_CATALOG } from "./mockCatalog";
import {
  bookVerdict,
  hashText,
  mockAnyDeath,
  mockFactors,
  mockTpk,
  seededRandom,
  wilson,
} from "./mockRisk";
import { MOCK_MODEL_REPORT, mockContributions, mockHistograms, mockSweep } from "./mockModel";
import { encounterProblems, suggestedSheet } from "./mockRules";
import { verdictFor } from "../shared/risk";
import type {
  AgentSheet,
  Catalog,
  ClassId,
  Encounter,
  ModelReport,
  Notice,
  Prediction,
  PresentationEncounter,
  PresentationScript,
  Presets,
  Simulation,
  SimulationRequest,
  Sweep,
  SweepRequest,
  ThreatPick,
  TpkApi,
} from "./types";

const SIMULATE_DELAY_MS = 300;
const DISAGREEMENT = 0.1; // 10 p.p., the threshold docs/api.md gives for model_disagrees

type Sleep = (ms: number, signal?: AbortSignal) => Promise<void>;

const realSleep: Sleep = (ms, signal) =>
  new Promise((resolve, reject) => {
    const timer = setTimeout(resolve, ms);
    signal?.addEventListener("abort", () => {
      clearTimeout(timer);
      reject(new DOMException("aborted", "AbortError"));
    });
  });

const party = (cls: ClassId[], nex: number): AgentSheet[] =>
  cls.map((c, i) => suggestedSheet(c, nex, `Agente ${i + 1}`));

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
        contributions: mockContributions(encounter, catalog),
      },
      in_training_range: book.ratio <= 2.75,
      notices: notices(book.band, tpk, book.ratio),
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
      ...mockHistograms(random, {
        n: request.n,
        tpk: tpks,
        deaths,
        partySize: request.party.length,
      }),
    };
  }

  async presentation(): Promise<PresentationScript> {
    const encounter = (
      key: string,
      role: PresentationEncounter["role"],
      title: string,
      threats: ThreatPick[],
    ): PresentationEncounter => ({
      key,
      role,
      title,
      story: "Quatro agentes de NEX 15% contra o roteiro de exemplo.",
      takeaway: "Texto de exemplo: o servidor traz o fechamento de cada combate.",
      party: party(FULL_PARTY, 15),
      threats,
    });
    return {
      source: "generic",
      simulations: 1000,
      seed: 2026,
      encounters: [
        encounter(
          "balanced_but_deadly",
          "book_says_balanced_but_deadly",
          "Equilibrado pelo livro",
          [
            { id: "generic_vd_60", count: 1 },
            { id: "generic_vd_10", count: 1 },
          ],
        ),
        encounter("clearly_easy", "easy", "Um combate tranquilo", [
          { id: "generic_vd_10", count: 1 },
        ]),
        encounter("near_certain_tpk", "near_certain_tpk", "TPK quase certo", [
          { id: "generic_vd_80", count: 1 },
          { id: "generic_vd_60", count: 1 },
        ]),
      ],
      scoreboard: {
        columns: ["Medida (rótulo TPK)", "Regra do livro (p. 177)", "Modelo treinado"],
        rows: [
          ["Separa encontros perigosos de seguros (AUC; 1 é perfeito)", "0,71", "0,93"],
          ["Erro médio contra 500 simulações (menor é melhor)", "0,19", "0,04"],
        ],
        caption: "Valores de exemplo: o servidor traz as métricas do treino.",
      },
    };
  }

  async model(): Promise<ModelReport> {
    return structuredClone(MOCK_MODEL_REPORT);
  }

  async sweep(request: SweepRequest): Promise<Sweep> {
    return { points: mockSweep(request, this.catalogFixture) };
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
          party: party(FULL_PARTY, 35),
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

function notices(band: string, tpk: number, ratio: number): Notice[] {
  const list: Notice[] = [];
  if ((band === "easy" || band === "balanced" || band === "very_easy") && tpk >= 0.35)
    list.push({
      id: "book_disagrees",
      text: "O livro diz que é tranquilo, mas a simulação mostra risco alto.",
    });
  if (ratio > 2.75)
    list.push({
      id: "outside_training",
      text: "Encontro fora do que o modelo viu no treino: trate o número com cautela.",
    });
  return list;
}
