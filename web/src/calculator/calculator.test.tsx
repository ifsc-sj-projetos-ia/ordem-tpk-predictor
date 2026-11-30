import { fireEvent, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { MockTpkApi } from "../api/mock";
import { renderScreen } from "../test-render";
import { MOCK_CATALOG } from "../api/mockCatalog";
import { suggestedSheet } from "../api/mockRules";
import { withClass } from "./AgentDrawer";
import { Calculator } from "./Calculator";
import { nextAgentName, sharedNex, withThreatCount } from "./encounterState";
import { messagesAt, messagesUnder } from "./problems";
import { noticesFor } from "./ResultPanel";
import { matchesThreat } from "./ThreatPanel";

describe("encounter state", () => {
  it("adds, updates and drops threat picks", () => {
    const one = withThreatCount([], "a", 1);
    expect(one).toEqual([{ id: "a", count: 1 }]);
    expect(withThreatCount(one, "a", 3)).toEqual([{ id: "a", count: 3 }]);
    expect(withThreatCount(one, "a", 0)).toEqual([]);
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

  it("searches threats without accents", () => {
    const threat = {
      id: "z",
      label: "Zumbi de Sangue",
      challenge_value: 20,
      category: "creature",
      element: "blood",
    };
    expect(matchesThreat(threat, "zumbi sangue")).toBe(true);
    expect(matchesThreat(threat, "vd 20")).toBe(true);
    expect(matchesThreat(threat, "conhecimento")).toBe(false);
  });
});

describe("Calculator", () => {
  it("shows the risk and updates it when a threat is added", async () => {
    renderScreen(
      <Calculator api={new MockTpkApi(undefined, async () => undefined)} catalog={MOCK_CATALOG} />,
    );
    const result = await screen.findByRole("region", { name: "Risco de TPK" });
    await within(result).findByText("Tenso");
    const before = within(result).getByText(/^\d+%$/, { selector: ".result-pct" }).textContent;
    fireEvent.click(screen.getByRole("button", { name: "Mais uma Ameaça genérica VD 80" }));
    await within(result).findByText("Mortal", {}, { timeout: 2000 });
    expect(within(result).getByText(/%$/, { selector: ".result-pct" }).textContent).not.toBe(
      before,
    );
  });

  it("confirms with a live simulation", async () => {
    renderScreen(
      <Calculator api={new MockTpkApi(undefined, async () => undefined)} catalog={MOCK_CATALOG} />,
    );
    await screen.findByText("Tenso");
    fireEvent.click(screen.getByRole("button", { name: "Confirmar com 1.000 simulações" }));
    expect(await screen.findByText(/1\.000 combates em \d+ ms/)).toBeInTheDocument();
  });

  it("edits a sheet in the drawer and shows the problem next to the field", async () => {
    renderScreen(
      <Calculator api={new MockTpkApi(undefined, async () => undefined)} catalog={MOCK_CATALOG} />,
    );
    await screen.findByText("Tenso");
    fireEvent.click(screen.getByRole("button", { name: /^Editar ficha de Agente 1/ }));
    const drawer = await screen.findByRole("dialog", { hidden: true });
    expect(within(drawer).getByText("Ficha de Agente 1")).toBeInTheDocument();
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
