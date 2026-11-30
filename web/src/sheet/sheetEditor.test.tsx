import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { describe, expect, it, vi } from "vitest";
import { MockTpkApi } from "../api/mock";
import { MOCK_CATALOG } from "../api/mockCatalog";
import { suggestedSheet } from "../api/mockRules";
import type { AgentSheet, Problem } from "../api/types";
import { SheetEditor } from "./SheetEditor";
import { withClass } from "./sheetEdits";
import { attributeProblems } from "./sheetProblems";

function EditorHarness(props: { start: AgentSheet; problems?: Problem[]; onClose?: () => void }) {
  const [agent, setAgent] = useState(props.start);
  return (
    <SheetEditor
      api={new MockTpkApi()}
      catalog={MOCK_CATALOG}
      agent={agent}
      index={0}
      problems={props.problems ?? []}
      onChange={setAgent}
      open
      onOpenChange={(open) => !open && props.onClose?.()}
    />
  );
}

const combatant = () => ({
  ...suggestedSheet("combatant", 5, "Arthur"),
  attributes: { agility: 2, strength: 3, intellect: 1, presence: 1, vigor: 2 },
});

describe("SheetEditor", () => {
  it("renders the sheet with its pools and Defense", () => {
    render(<EditorHarness start={combatant()} />);
    expect(screen.getByRole("dialog", { name: "Ficha de Arthur" })).toBeInTheDocument();
    expect(screen.getByLabelText("Agente")).toHaveValue("Arthur");
    // PV 20 + VIG 2; SAN 12; PE 2 + PRE 1; Defesa 10 + AGI 2 + light 5
    expect(screen.getByRole("img", { name: "Vida 22 de 22" })).toBeInTheDocument();
    expect(screen.getByRole("img", { name: "Sanidade 12 de 12" })).toBeInTheDocument();
    expect(screen.getByRole("img", { name: "Esforço 3 de 3" })).toBeInTheDocument();
    expect(screen.getByText("17")).toBeInTheDocument();
    expect(screen.getAllByRole("tooltip")).toHaveLength(2);
  });

  it("changes an attribute with the arrow keys and the +/− buttons, within 0 to 5", async () => {
    const user = userEvent.setup();
    render(<EditorHarness start={combatant()} />);
    const vigor = screen.getByRole("spinbutton", { name: "Vigor" });
    await user.click(vigor);
    await user.keyboard("{ArrowUp}{ArrowRight}");
    expect(vigor).toHaveAttribute("aria-valuenow", "4");
    expect(screen.getByRole("img", { name: "Vida 24 de 24" })).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Aumentar Vigor" }));
    await user.keyboard("{ArrowUp}");
    expect(vigor).toHaveAttribute("aria-valuenow", "5");
    await user.keyboard("{ArrowDown}");
    expect(vigor).toHaveAttribute("aria-valuenow", "4");

    const intellect = screen.getByRole("spinbutton", { name: "Intelecto" });
    await user.click(intellect);
    await user.click(screen.getByRole("button", { name: "Diminuir Intelecto" }));
    expect(intellect).toHaveAttribute("aria-valuenow", "0");
    expect(screen.getByRole("button", { name: "Diminuir Intelecto" })).toBeDisabled();
  });

  it("shows each server problem next to its field", () => {
    const problems = [
      { field: "party[0].attributes", message: "Força 6 está fora do intervalo 0 a 5." },
      { field: "party[0].attributes", message: "A soma dos atributos deve ser 9." },
      { field: "party[0].weapon", message: "Arma fora da classe." },
      { field: "party[0].grades.melee", message: "Grau de Luta exige NEX 35%." },
      { field: "party[1].nex", message: "De outro agente." },
    ];
    render(<EditorHarness start={combatant()} problems={problems} />);
    expect(screen.getByRole("spinbutton", { name: "Força" })).toHaveAttribute(
      "aria-invalid",
      "true",
    );
    expect(screen.getByRole("spinbutton", { name: "Força" })).toHaveAccessibleDescription(
      "FOR Força 6 está fora do intervalo 0 a 5.",
    );
    expect(screen.getByText("A soma dos atributos deve ser 9.")).toBeInTheDocument();
    expect(screen.getByLabelText("Arma")).toHaveAttribute("aria-invalid", "true");
    expect(screen.getByText("Arma fora da classe.")).toBeInTheDocument();
    expect(screen.getByLabelText("Luta")).toHaveAttribute("aria-invalid", "true");
    expect(screen.queryByText("De outro agente.")).not.toBeInTheDocument();
  });

  it("offers only the class's weapons and follows a class change", async () => {
    const user = userEvent.setup();
    render(<EditorHarness start={combatant()} />);
    const names = () =>
      within(screen.getByLabelText("Arma"))
        .getAllByRole("option")
        .map((option) => option.getAttribute("value"));
    expect(names()).toContain("sword");
    await user.selectOptions(screen.getByLabelText("Classe"), "occultist");
    const allowed = MOCK_CATALOG.classes.find((c) => c.id === "occultist")!.weapons;
    expect(names()).toEqual(allowed);
    expect(names()).not.toContain("sword");
  });

  it("closes on Escape", async () => {
    const user = userEvent.setup();
    const onClose = vi.fn();
    render(<EditorHarness start={combatant()} onClose={onClose} />);
    await user.keyboard("{Escape}");
    expect(onClose).toHaveBeenCalled();
  });
});

describe("sheet helpers", () => {
  it("keeps the weapon legal when the class changes", () => {
    const changed = withClass(suggestedSheet("combatant", 10), "occultist", MOCK_CATALOG);
    expect(changed.weapon).not.toBe("sword");
    expect(changed).not.toHaveProperty("protection");
  });

  it("routes attribute problems to the one attribute they name", () => {
    const sorted = attributeProblems(
      [
        { field: "party[0].attributes.vigor", message: "Vigor alto." },
        { field: "party[0].attributes", message: "Em 0 estão: Força, Vigor." },
        { field: "party[0].attributes", message: "Presença 6 está fora." },
      ],
      0,
    );
    expect(sorted.byAttribute).toEqual({
      vigor: ["Vigor alto."],
      presence: ["Presença 6 está fora."],
    });
    expect(sorted.general).toEqual(["Em 0 estão: Força, Vigor."]);
  });
});
