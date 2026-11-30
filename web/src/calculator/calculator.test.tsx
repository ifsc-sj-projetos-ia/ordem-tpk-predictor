import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { MockTpkApi } from "../api/mock";
import { renderScreen } from "../test-render";
import { MOCK_CATALOG } from "../api/mockCatalog";
import { suggestedSheet } from "../api/mockRules";
import type { Notice, Presets } from "../api/types";
import { withClass } from "../sheet/sheetEdits";
import { Calculator } from "./Calculator";
import {
  EMPTY_ENCOUNTER,
  encounterReducer,
  nextAgentName,
  sharedNex,
  stepThreat,
  withThreatCount,
} from "./encounterState";
import { messagesAt, messagesUnder } from "./problems";
import {
  approximationFor,
  ModelFigure,
  noticeFor,
  ResultsPanel,
  SimulationFigure,
} from "./ResultsPanel";
import { filterThreats, readyAgents, rosterOrder, sheetNearNex, tileMove } from "./roster";

describe("encounter state", () => {
  it("adds, updates and drops threat picks", () => {
    const one = withThreatCount([], "a", 1);
    expect(one).toEqual([{ id: "a", count: 1 }]);
    expect(withThreatCount(one, "a", 3)).toEqual([{ id: "a", count: 3 }]);
    expect(withThreatCount(one, "a", 0)).toEqual([]);
  });

  it("steps roster counts up and down inside the limits", () => {
    const two = stepThreat(stepThreat([], "a", 1, 3), "a", 1, 3);
    expect(two).toEqual([{ id: "a", count: 2 }]);
    const full = stepThreat(two, "b", 1, 3);
    expect(full).toEqual([
      { id: "a", count: 2 },
      { id: "b", count: 1 },
    ]);
    expect(stepThreat(full, "a", 1, 3)).toBe(full);
    expect(stepThreat(full, "b", -1, 3)).toEqual([{ id: "a", count: 2 }]);
    expect(stepThreat([], "a", -1, 3)).toEqual([]);
  });

  it("knows the shared NEX and the next free name", () => {
    const a = suggestedSheet("combatant", 10, "Agente 1");
    const b = suggestedSheet("occultist", 10, "Agente 3");
    expect(sharedNex([a, b])).toBe(10);
    expect(sharedNex([a, { ...b, nex: 20 }])).toBeNull();
    expect(nextAgentName([a, b])).toBe("Agente 2");
  });

  it("sets each side's level apart and keeps them through a new fight", () => {
    const casual = encounterReducer(EMPTY_ENCOUNTER, { type: "set_tactics", tactics: 2 });
    expect([casual.party_tactics, casual.gm_tactics, casual.gm_mercy]).toEqual([2, 5, 0.5]);
    const random = { type: "set_gm_style" as const, style: { gm_tactics: 0, gm_mercy: 0 } };
    const drawn = encounterReducer(encounterReducer(casual, random), {
      type: "load",
      party: [],
      threats: [],
    });
    expect([drawn.party_tactics, drawn.gm_tactics, drawn.gm_mercy]).toEqual([2, 0, 0]);
    const remembered = { type: "load" as const, party: [], threats: [], party_tactics: 15 };
    expect(encounterReducer(casual, remembered).party_tactics).toBe(15);
  });

  it("keeps the weapon legal when the class changes", () => {
    const fighter = suggestedSheet("combatant", 10);
    const changed = withClass(fighter, "occultist", MOCK_CATALOG);
    expect(changed.weapon).not.toBe("sword");
    expect(changed).not.toHaveProperty("protection");
  });
});

describe("rosters", () => {
  it("filters threats by VD band and element", () => {
    const ids = (band: string, element: string) =>
      filterThreats(MOCK_CATALOG.threats, { band, element }).map((t) => t.challenge_value);
    expect(ids("low", "")).toEqual([10, 20, 40]);
    expect(ids("mid", "blood")).toEqual([100]);
    expect(ids("", "")).toHaveLength(MOCK_CATALOG.threats.length);
    expect(ids("", "none")).toEqual([]);
  });

  it("puts threats with a portrait first, then orders by VD", () => {
    const threat = (id: string, vd: number, portrait?: string) => ({
      id,
      label: id,
      challenge_value: vd,
      category: "creature",
      ...(portrait ? { portrait } : {}),
    });
    const ordered = rosterOrder([
      threat("plain_10", 10),
      threat("drawn_80", 80, "/art/threats/drawn_80.webp"),
      threat("plain_5", 5),
      threat("drawn_20", 20, "/art/threats/drawn_20.webp"),
    ]);
    expect(ordered.map((t) => t.id)).toEqual(["drawn_20", "drawn_80", "plain_5", "plain_10"]);
  });

  it("moves through the grid with the arrows and stops at the edges", () => {
    expect(tileMove(3, "ArrowRight", 7, 28)).toBe(4);
    expect(tileMove(3, "ArrowDown", 7, 28)).toBe(10);
    expect(tileMove(3, "ArrowUp", 7, 28)).toBe(3);
    expect(tileMove(27, "ArrowRight", 7, 28)).toBe(27);
    expect(tileMove(10, "Home", 7, 28)).toBe(0);
    expect(tileMove(10, "End", 7, 28)).toBe(27);
    expect(tileMove(10, "a", 7, 28)).toBeNull();
  });

  it("lists each ready agent once, the iconic ones first, near the party's NEX", () => {
    const presets: Presets = {
      parties: [
        { id: "p5", label: "", nex: 5, party: [suggestedSheet("combatant", 5, "Bruno")] },
        { id: "p20", label: "", nex: 20, party: [suggestedSheet("combatant", 20, "Bruno")] },
        {
          id: "show",
          label: "",
          nex: 10,
          iconic: true,
          party: [{ ...suggestedSheet("occultist", 10, "Arthur"), portrait: "/art/a.webp" }],
        },
      ],
      scenarios: [],
    };
    const agents = readyAgents(presets);
    expect(agents.map((a) => a.name)).toEqual(["Arthur", "Bruno"]);
    expect(agents[0]!.portrait).toBe("/art/a.webp");
    expect(sheetNearNex(agents[1]!, 15).nex).toBe(20);
    expect(sheetNearNex(agents[1]!, 5).nex).toBe(5);
  });
});

describe("problems and notices", () => {
  const problems = [
    { field: "party[0].attributes.strength", message: "Força acima de 3 só com aumento de NEX." },
    { field: "party[10].weapon", message: "Arma" },
    { field: "threats", message: "Escolha pelo menos uma ameaça." },
  ];

  it("finds messages for a field and what is inside it", () => {
    expect(messagesAt(problems, "threats")).toEqual(["Escolha pelo menos uma ameaça."]);
    expect(messagesUnder(problems, "party[0]")).toEqual([
      "Força acima de 3 só com aumento de NEX.",
    ]);
    expect(messagesUnder(problems, "party[1]")).toEqual([]);
  });

  it("speaks up only when there is no model answer", () => {
    const valid = { valid: true, problems: [], model: { available: true }, notices: [] };
    expect(noticeFor({ ...valid, in_training_range: false })).toBeUndefined();
    expect(noticeFor({ ...valid, model: { available: false } })).toBe(
      "sem modelo: use a simulação",
    );
    const book = { id: "book_disagrees", text: "O livro diz equilibrado, mas..." };
    expect(noticeFor({ ...valid, notices: [book] })).toBeUndefined();
  });

  it("takes the approximated threats from their own notice", () => {
    const valid = { valid: true, problems: [], notices: [] };
    expect(approximationFor(valid)).toBeUndefined();
    const text = "Simulação e modelo aproximam as habilidades especiais de Nidere.";
    const notices = [{ id: "simulator_approximates", text }];
    expect(approximationFor({ ...valid, notices })).toBe(text);
  });
});

const renderCalculator = () =>
  renderScreen(
    <Calculator api={new MockTpkApi(undefined, async () => undefined)} catalog={MOCK_CATALOG} />,
  );

const SIMULATED = {
  n: 1000,
  elapsed_ms: 140,
  p_tpk: { value: 0.17, low: 0.15, high: 0.19 },
  p_any_death: { value: 0.5 },
  rounds: { median: 4, p10: 2, p90: 7 },
  model_disagrees: false,
};

const PREDICTION = {
  busy: false,
  failed: false,
  prediction: {
    valid: true,
    problems: [],
    book: { vd_sum: 90, nex_sum: 60, ratio: 1.5, band: "hard" as const, label: "Difícil" },
    model: { available: true, p_tpk: { value: 0.18 }, p_any_death: { value: 0.52 } },
    in_training_range: true,
    notices: [] as Notice[],
  },
};

describe("result figures", () => {
  const simulationFigure = (state: Parameters<typeof SimulationFigure>[0]["state"]) =>
    renderScreen(<SimulationFigure state={state} onRetry={() => {}} />);

  it("shows the model's number with its one line", () => {
    renderScreen(<ModelFigure prediction={PREDICTION} />);
    expect(screen.getByText("18%")).toBeInTheDocument();
    expect(screen.getByText("alguma morte 52%")).toBeInTheDocument();
  });

  it("says what is missing instead of a number", () => {
    const none = (prediction: object, failed = false) =>
      renderScreen(<ModelFigure prediction={{ busy: false, failed, prediction } as never} />);
    none({ valid: false, problems: [{ field: "threats", message: "Escolha" }] });
    expect(screen.getByText("escolha uma ameaça")).toBeInTheDocument();
    none({ valid: true, problems: [], model: { available: false } });
    expect(screen.getByText("modelo indisponível")).toBeInTheDocument();
    none(undefined as never, true);
    expect(screen.getByText("sem resposta do servidor")).toBeInTheDocument();
    expect(screen.getAllByText("—")).toHaveLength(3);
  });

  it("shows a dash before a simulation can run", () => {
    simulationFigure({ status: "idle" });
    expect(screen.getByText("—")).toBeInTheDocument();
    expect(screen.queryByRole("button")).not.toBeInTheDocument();
  });

  it("offers a retry after a failed simulation", () => {
    simulationFigure({ status: "error" });
    expect(screen.getByRole("button", { name: /Tentar de novo/ })).toBeInTheDocument();
  });

  it("shows the simulation's number and interval once done", () => {
    simulationFigure({ status: "done", simulation: SIMULATED });
    expect(screen.getByText("17%")).toBeInTheDocument();
    expect(screen.getByText("15–19%")).toBeInTheDocument();
    expect(screen.getByText("1.000 combates")).toBeInTheDocument();
  });

  it("drops an interval that rounds to the number itself", () => {
    const none = { ...SIMULATED, p_tpk: { value: 0, low: 0, high: 0.004 } };
    simulationFigure({ status: "done", simulation: none });
    expect(screen.getAllByText("0%")).toHaveLength(1);
  });

  it("says it is running while the simulation runs", () => {
    simulationFigure({ status: "running" });
    expect(screen.getByText("simulando 1.000…")).toBeInTheDocument();
  });
});

describe("ResultsPanel", () => {
  const panel = (prediction = PREDICTION) =>
    renderScreen(
      <ResultsPanel
        api={new MockTpkApi(undefined, async () => undefined)}
        catalog={MOCK_CATALOG}
        encounter={{
          party: [suggestedSheet("combatant", 10)],
          threats: [{ id: "generic_vd_20", count: 1 }],
        }}
        prediction={prediction}
        simulation={{ status: "idle" }}
        onSimulate={() => {}}
        onStep={() => {}}
      />,
    );

  it("shows the rulebook's verdict beside the numbers", () => {
    panel();
    expect(screen.getByText("Livro: Difícil")).toBeInTheDocument();
    expect(screen.queryByText(/fora do treino/)).not.toBeInTheDocument();
  });

  it("keeps the model as the headline outside the training", () => {
    panel({ ...PREDICTION, prediction: { ...PREDICTION.prediction, in_training_range: false } });
    expect(screen.queryByText(/fora do treino/)).not.toBeInTheDocument();
    expect(screen.getByText("18%")).toBeInTheDocument();
  });

  it("marks approximated abilities with the threat names in a tooltip", () => {
    const text = "Simulação e modelo aproximam as habilidades especiais de Nidere.";
    const notices = [{ id: "simulator_approximates", text }];
    panel({ ...PREDICTION, prediction: { ...PREDICTION.prediction, notices } });
    expect(screen.getByLabelText(`Habilidades aproximadas. ${text}`)).toBeInTheDocument();
    expect(screen.getByRole("tooltip", { hidden: true })).toHaveTextContent("Nidere");
  });

  it("switches between this fight's reasons and the model's statistics", async () => {
    const user = userEvent.setup();
    panel();
    const why = screen.getByRole("tab", { name: "Combate" });
    const model = screen.getByRole("tab", { name: "Modelo" });
    expect(why).toHaveAttribute("aria-selected", "true");
    expect(screen.getByRole("tabpanel")).toHaveTextContent("Como o modelo chegou nesse número");
    await user.click(model);
    expect(model).toHaveAttribute("aria-selected", "true");
    expect(
      await screen.findByRole("table", { name: "Modelo contra a regra do livro" }),
    ).toBeInTheDocument();
    expect(screen.queryByText("Como o modelo chegou nesse número")).not.toBeInTheDocument();
  });
});

const pct = (result: HTMLElement) =>
  within(result).getAllByText(/%$/, { selector: ".result-pct" })[0]?.textContent;

describe("Calculator", () => {
  it("shows the risk and updates it when a threat tile is picked and dropped", async () => {
    renderCalculator();
    const result = await screen.findByRole("region", { name: "Risco de TPK" });
    await within(result).findByText(/^alguma morte/);
    const before = pct(result);
    const tile = screen.getByRole("button", { name: /^Adicionar Ameaça genérica VD 80/ });
    fireEvent.click(tile);
    expect(tile).toHaveAccessibleName("Adicionar Ameaça genérica VD 80, VD 80, 1 no combate");
    await waitFor(() => expect(pct(result)).not.toBe(before), { timeout: 2000 });
    fireEvent.contextMenu(tile);
    await waitFor(() => expect(pct(result)).toBe(before), { timeout: 2000 });
    expect(tile).toHaveAccessibleName("Adicionar Ameaça genérica VD 80, VD 80");
  });

  it("walks the threat grid with the keyboard and removes with Delete", async () => {
    renderCalculator();
    await screen.findByText(/^alguma morte/);
    const tiles = within(screen.getByRole("list", { name: "Catálogo de ameaças" })).getAllByRole(
      "button",
      { name: /^Adicionar/ },
    );
    expect(tiles[0]).toHaveAttribute("tabindex", "0");
    tiles[0]!.focus();
    fireEvent.keyDown(tiles[0]!, { key: "ArrowRight" });
    expect(tiles[1]).toHaveFocus();
    expect(tiles[1]).toHaveAttribute("tabindex", "0");
    expect(tiles[0]).toHaveAttribute("tabindex", "-1");
    fireEvent.keyDown(tiles[1]!, { key: "ArrowDown" });
    expect(tiles[1]).toHaveFocus(); // 8 tiles, 7 columns: no tile under the second one
    expect(tiles[1]).toHaveAccessibleName(/2 no combate$/);
    fireEvent.keyDown(tiles[1]!, { key: "Delete" });
    expect(tiles[1]).toHaveAccessibleName(/1 no combate$/);
  });

  it("switches the big agent from the party row and adds a custom agent", async () => {
    renderCalculator();
    await screen.findByText(/^alguma morte/);
    expect(
      screen.getByRole("button", { name: /^Editar ficha de Joui Jouki:/ }),
    ).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Escolher Dante" }));
    expect(screen.getByRole("button", { name: /^Editar ficha de Dante:/ })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Escolher Dante" })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
    fireEvent.click(screen.getByRole("button", { name: "Adicionar agente" }));
    const roster = await screen.findByRole("dialog", { name: "Agentes" });
    expect(await within(roster).findByRole("button", { name: "Arthur Cervero" })).toBeDisabled();
    fireEvent.click(within(roster).getByRole("button", { name: "Agente personalizado" }));
    expect(await screen.findByText("Ficha de Agente 1")).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: /^Editar ficha de Agente 1:/, hidden: true }),
    ).toBeInTheDocument();
  });

  it("brings a removed agent back with one click", async () => {
    renderCalculator();
    await screen.findByText(/^alguma morte/);
    expect(screen.queryByRole("button", { name: "Desfazer" })).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Remover Joui Jouki" }));
    expect(screen.queryByRole("button", { name: "Escolher Joui Jouki" })).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Desfazer" }));
    expect(screen.getByRole("button", { name: "Escolher Joui Jouki" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Desfazer" })).not.toBeInTheDocument();
  });

  it("simulates on its own and sums up who falls, how long and what hurts", async () => {
    renderCalculator();
    expect(await screen.findByText("1.000 combates", {}, { timeout: 3000 })).toBeInTheDocument();
    expect(screen.getByText(/^Joui Jouki: cai em/)).toBeInTheDocument();
    expect(screen.getByRole("region", { name: "Duração" })).toHaveTextContent(/rodadas/);
    expect(screen.getByRole("region", { name: "Mais perigosa" })).toHaveTextContent("%");
  });

  it("applies one more threat from the quick tuning", async () => {
    renderCalculator();
    const more = await screen.findByRole("button", { name: /^Mais um: .*TPK/ }, { timeout: 3000 });
    const before = screen.getByRole("heading", { name: "Ameaças" }).parentElement?.textContent;
    fireEvent.click(more);
    await waitFor(() =>
      expect(screen.getByRole("heading", { name: "Ameaças" }).parentElement?.textContent).not.toBe(
        before,
      ),
    );
  });

  it("edits a sheet in the drawer and shows the problem next to the field", async () => {
    renderCalculator();
    await screen.findByText(/^alguma morte/);
    fireEvent.click(screen.getByRole("button", { name: /^Editar ficha de Joui Jouki/ }));
    const drawer = await screen.findByRole("dialog", { hidden: true });
    expect(within(drawer).getByText("Ficha de Joui Jouki")).toBeInTheDocument();
    const strength = within(drawer).getByRole("spinbutton", { name: "Força", hidden: true });
    fireEvent.keyDown(strength, { key: "ArrowUp" });
    expect(
      await within(drawer).findByText(
        "Força acima de 3 só com aumento de NEX.",
        {},
        { timeout: 2000 },
      ),
    ).toBeInTheDocument();
    expect(screen.getByText("corrija os campos marcados")).toBeInTheDocument();
  });
});

describe("Nível de jogo", () => {
  it("starts atenta and asks the model again at the level picked", async () => {
    const user = userEvent.setup();
    const api = new MockTpkApi(undefined, async () => undefined);
    const asked: (number | undefined)[] = [];
    const predict = api.predict.bind(api);
    api.predict = (encounter) => {
      asked.push(encounter.party_tactics);
      return predict(encounter);
    };
    renderScreen(<Calculator api={api} catalog={MOCK_CATALOG} />);
    // the agents' level lives with the party, the GM's on the threats' panel
    const party = screen.getByRole("region", { name: /Grupo/ });
    const level = within(party).getByRole("radiogroup", { name: "Nível de jogo dos agentes" });
    expect(within(level).getByRole("radio", { name: "Agentes atentos" })).toBeChecked();
    await user.click(within(level).getByRole("radio", { name: "Agentes casuais" }));
    await waitFor(() => expect(asked).toContain(2), { timeout: 2000 });
    await user.click(within(level).getByRole("radio", { name: "Agentes casuais" }));
    expect(within(level).getByRole("radio", { name: "Agentes casuais" })).toBeChecked();
  });
});

describe("Estilo do mestre", () => {
  it("starts equilibrado and asks the model again with the GM style picked", async () => {
    const user = userEvent.setup();
    const api = new MockTpkApi(undefined, async () => undefined);
    const asked: [number | undefined, number | undefined][] = [];
    const predict = api.predict.bind(api);
    api.predict = (encounter) => {
      asked.push([encounter.gm_tactics, encounter.gm_mercy]);
      return predict(encounter);
    };
    renderScreen(<Calculator api={api} catalog={MOCK_CATALOG} />);
    const threats = screen.getByRole("region", { name: /Ameaças/ });
    const gm = within(threats).getByRole("radiogroup", { name: "Estilo do mestre" });
    expect(within(gm).getByRole("radio", { name: "Mestre equilibrado" })).toBeChecked();
    await user.click(within(gm).getByRole("radio", { name: "Mestre otimizado" }));
    await waitFor(() => expect(asked).toContainEqual([50, 0]), { timeout: 2000 });
    await user.click(within(gm).getByRole("radio", { name: "Mestre aleatório" }));
    await waitFor(() => expect(asked).toContainEqual([0, 0]), { timeout: 2000 });
    expect(within(gm).getByRole("radio", { name: "Mestre aleatório" })).toBeChecked();
  });
});

describe("Surpresa", () => {
  it("starts with no surprise and sends the side picked to the simulation", async () => {
    const user = userEvent.setup();
    const api = new MockTpkApi(undefined, async () => undefined);
    const asked: (string | undefined)[] = [];
    const simulate = api.simulate.bind(api);
    api.simulate = (request, signal) => {
      asked.push(request.surprise);
      return simulate(request, signal);
    };
    renderScreen(<Calculator api={api} catalog={MOCK_CATALOG} />);
    // a GM-side setting: it sits with the GM's style on the threats' panel
    const threats = screen.getByRole("region", { name: /Ameaças/ });
    const surprise = within(threats).getByRole("radiogroup", { name: "Surpresa" });
    expect(within(surprise).getByRole("radio", { name: "Sem surpresa" })).toBeChecked();
    await user.click(within(surprise).getByRole("radio", { name: "Agentes surpreendidos" }));
    await waitFor(() => expect(asked).toContain("party"), { timeout: 2000 });
  });

  it("keeps the surprise the draw brings", async () => {
    const user = userEvent.setup();
    const api = new MockTpkApi(undefined, async () => undefined);
    const draw = api.randomEncounter.bind(api);
    api.randomEncounter = async (request) => ({ ...(await draw(request)), surprise: "threats" });
    renderScreen(<Calculator api={api} catalog={MOCK_CATALOG} />);
    await user.click(screen.getByRole("button", { name: "Sortear encontro" }));
    const surprise = screen.getByRole("radiogroup", { name: "Surpresa" });
    await waitFor(() =>
      expect(within(surprise).getByRole("radio", { name: "Ameaças surpreendidas" })).toBeChecked(),
    );
  });
});

describe("O Anfitrião", () => {
  const agentNames = () =>
    within(screen.getByRole("list", { name: "Agentes do grupo" }))
      .queryAllByRole("button", { name: /Escolher/ })
      .map((b) => b.getAttribute("aria-label"));

  it("fills the encounter, then redraws only the threats for the same party", async () => {
    const user = userEvent.setup();
    renderCalculator();
    await user.click(screen.getByRole("button", { name: "Sortear encontro" }));
    await waitFor(() => expect(agentNames().length).toBeGreaterThan(0));
    const names = agentNames();
    const keep = screen.getByRole("button", { name: "Sortear só as ameaças" });
    keep.focus();
    await user.keyboard("{Enter}");
    await waitFor(() => expect(keep).toBeEnabled());
    expect(agentNames()).toEqual(names);
  });

  it("puts the starting encounter back after a draw", async () => {
    const user = userEvent.setup();
    const api = new MockTpkApi(undefined, async () => undefined);
    // a fixed draw: a random one can repeat the starting names
    api.randomEncounter = async () => ({
      party: [suggestedSheet("occultist", 20, "Sorteado")],
      threats: [],
      surprise: "none",
      party_tactics: 5,
      gm_tactics: 5,
      gm_mercy: 0.5,
    });
    renderScreen(<Calculator api={api} catalog={MOCK_CATALOG} />);
    await waitFor(() => expect(agentNames().length).toBeGreaterThan(0));
    const start = agentNames();
    await user.click(screen.getByRole("button", { name: "Sortear encontro" }));
    await waitFor(() => expect(agentNames()).not.toEqual(start));
    const reset = screen.getByRole("button", { name: "Voltar ao encontro inicial" });
    await user.click(reset);
    await waitFor(() => expect(agentNames()).toEqual(start));
  });

  it("leaves the encounter as it was when the draw fails", async () => {
    const api = new MockTpkApi(undefined, async () => undefined);
    api.randomEncounter = () => Promise.reject(new Error("offline"));
    renderScreen(<Calculator api={api} catalog={MOCK_CATALOG} />);
    await waitFor(() => expect(agentNames().length).toBeGreaterThan(0));
    const before = agentNames();
    const button = screen.getByRole("button", { name: "Sortear encontro" });
    fireEvent.click(button);
    await waitFor(() => expect(button).toBeEnabled());
    expect(agentNames()).toEqual(before);
  });
});
