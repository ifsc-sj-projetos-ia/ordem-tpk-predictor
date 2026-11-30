import { fireEvent, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { MockTpkApi } from "../api/mock";
import { renderScreen } from "../test-render";
import { MOCK_CATALOG } from "../api/mockCatalog";
import { suggestedSheet } from "../api/mockRules";
import type { Presets } from "../api/types";
import { withClass } from "./AgentSheet";
import { Calculator } from "./Calculator";
import { nextAgentName, sharedNex, stepThreat, withThreatCount } from "./encounterState";
import { messagesAt, messagesUnder } from "./problems";
import { noticesFor } from "./ResultBar";
import { filterThreats, readyAgents, sheetNearNex, tileMove } from "./roster";
import { sheetStats } from "./sheetStats";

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
    expect(ids("low", "")).toEqual([10, 20]);
    expect(ids("high", "blood")).toEqual([100]);
    expect(ids("", "")).toHaveLength(MOCK_CATALOG.threats.length);
    expect(ids("", "none")).toEqual([]);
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

describe("sheet stats", () => {
  const fighter = {
    ...suggestedSheet("combatant", 10, "Helena"),
    attributes: { agility: 2, strength: 3, intellect: 1, presence: 1, vigor: 2 },
    protection: "light",
  };

  it("derives hit points, the pools and defense like configs/rules.yaml", () => {
    // NEX 10 is one level after the first: HP 20 + 2, then 4 + 2; PE 2 + 1, then 2 + 1.
    expect(sheetStats(fighter, MOCK_CATALOG)).toEqual({
      hitPoints: 28,
      sanity: 15,
      effort: 6,
      defense: 17,
      armor: 5,
    });
  });

  it("lets the GM's overrides win", () => {
    const tank = {
      ...fighter,
      overrides: {
        max_hit_points: { value: 40, note: "trilha" },
        defense: { value: 20, note: "poder" },
      },
    };
    expect(sheetStats(tank, MOCK_CATALOG)).toMatchObject({ hitPoints: 40, defense: 20 });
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

  it("adds the client's notices once", () => {
    const notices = noticesFor(
      {
        valid: true,
        problems: [],
        model: { available: false },
        in_training_range: false,
        notices: [],
      },
      { status: "idle" },
    );
    expect(notices.map((n) => n.id)).toEqual(["model_unavailable", "outside_training"]);
  });
});

const renderCalculator = () =>
  renderScreen(
    <Calculator api={new MockTpkApi(undefined, async () => undefined)} catalog={MOCK_CATALOG} />,
  );

const pct = (result: HTMLElement) =>
  within(result).getByText(/%$/, { selector: ".result-pct" }).textContent;

describe("Calculator", () => {
  it("shows the risk and updates it when a threat tile is picked and dropped", async () => {
    renderCalculator();
    const result = await screen.findByRole("region", { name: "Risco de TPK" });
    await within(result).findByText("Tenso");
    const before = pct(result);
    const tile = screen.getByRole("button", { name: /^Adicionar Ameaça genérica VD 80/ });
    fireEvent.click(tile);
    expect(tile).toHaveAccessibleName("Adicionar Ameaça genérica VD 80, VD 80, 1 no combate");
    await within(result).findByText("Mortal", {}, { timeout: 2000 });
    expect(pct(result)).not.toBe(before);
    fireEvent.contextMenu(tile);
    await within(result).findByText("Tenso", {}, { timeout: 2000 });
    expect(tile).toHaveAccessibleName("Adicionar Ameaça genérica VD 80, VD 80");
  });

  it("walks the threat grid with the keyboard and removes with Delete", async () => {
    renderCalculator();
    await screen.findByText("Tenso");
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
    await screen.findByText("Tenso");
    expect(screen.getByText("Agente 1", { selector: "p" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Escolher Agente 3" }));
    expect(screen.getByText("Agente 3", { selector: "p" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Escolher Agente 3" })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
    fireEvent.click(screen.getByRole("button", { name: "Adicionar agente" }));
    const roster = await screen.findByRole("dialog", { name: "Agentes" });
    expect(await within(roster).findByRole("button", { name: "Agente 2" })).toBeDisabled();
    fireEvent.click(within(roster).getByRole("button", { name: "Agente personalizado" }));
    expect(await screen.findByText("Ficha de Agente 5")).toBeInTheDocument();
    expect(screen.getByText("Agente 5", { selector: "p" })).toBeInTheDocument();
  });

  it("confirms with a live simulation", async () => {
    renderCalculator();
    await screen.findByText("Tenso");
    fireEvent.click(screen.getByRole("button", { name: "Confirmar com 1.000 simulações" }));
    expect(await screen.findByText(/1\.000 combates em \d+ ms/)).toBeInTheDocument();
  });

  it("edits an attribute on the sheet pentagram and shows the problem under it", async () => {
    renderCalculator();
    await screen.findByText("Tenso");
    fireEvent.click(screen.getByRole("button", { name: /^Editar ficha de Agente 1/ }));
    const drawer = await screen.findByRole("dialog", { hidden: true });
    expect(within(drawer).getByText("Ficha de Agente 1")).toBeInTheDocument();
    fireEvent.click(within(drawer).getByRole("button", { name: /^Força \d$/, hidden: true }));
    const raise = within(drawer).getByRole("button", { name: "Aumentar Força", hidden: true });
    fireEvent.click(raise);
    expect(
      await within(drawer).findByText(
        "Força acima de 3 só com aumento de NEX.",
        {},
        { timeout: 2000 },
      ),
    ).toBeInTheDocument();
    expect(screen.getByText("Corrija os campos marcados")).toBeInTheDocument();
  });
});
