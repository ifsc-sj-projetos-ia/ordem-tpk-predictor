import { fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it } from "vitest";
import { MockTpkApi } from "../api/mock";
import { MOCK_CATALOG } from "../api/mockCatalog";
import { Presentation } from "./PresentationPage";
import { mainModelName, metricRows } from "./script";
import { buildSteps, isRevealed, keyDelta, moveStep, stepFromHash, stepHash } from "./steps";

describe("steps", () => {
  const steps = buildSteps(3);

  it("has an intro, six steps per encounter and the metrics", () => {
    expect(steps).toHaveLength(1 + 3 * 6 + 1);
    expect(steps[0]).toEqual({ kind: "intro" });
    expect(steps[1]).toEqual({ kind: "encounter", encounter: 0, phase: 0 });
    expect(steps.at(-1)).toEqual({ kind: "metrics" });
  });

  it("keeps moves inside the list", () => {
    expect(moveStep(0, -1, steps.length)).toBe(0);
    expect(moveStep(steps.length - 1, 1, steps.length)).toBe(steps.length - 1);
    expect(moveStep(3, 1, steps.length)).toBe(4);
  });

  it("maps arrows, clicker keys and Home/End", () => {
    expect(keyDelta("ArrowRight", 4, 20)).toBe(1);
    expect(keyDelta("PageDown", 4, 20)).toBe(1);
    expect(keyDelta("ArrowLeft", 4, 20)).toBe(-1);
    expect(keyDelta("PageUp", 4, 20)).toBe(-1);
    expect(keyDelta("Home", 4, 20)).toBe(-4);
    expect(keyDelta("End", 4, 20)).toBe(15);
    expect(keyDelta("a", 4, 20)).toBeNull();
  });

  it("round-trips the step through the address hash", () => {
    expect(stepFromHash(stepHash(7))).toBe(7);
    expect(stepFromHash("")).toBe(0);
    expect(stepFromHash("#outro")).toBe(0);
  });

  it("reveals parts cumulatively", () => {
    const atModel = { kind: "encounter", encounter: 0, phase: 2 } as const;
    expect(isRevealed(atModel, "book")).toBe(true);
    expect(isRevealed(atModel, "model")).toBe(true);
    expect(isRevealed(atModel, "simulator")).toBe(false);
    expect(isRevealed({ kind: "intro" }, "lineup")).toBe(false);
  });
});

describe("metric rows", () => {
  it("puts the shipped model against the rulebook in plain words", async () => {
    const script = await new MockTpkApi().presentation();
    const rows = metricRows(script.metrics!);
    expect(rows[0]).toEqual({
      label: "Acerta qual de dois combates é o mais perigoso",
      rulebook: "71%",
      model: "93%",
    });
    expect(rows[1]).toMatchObject({ rulebook: "19,0 p.p.", model: "4,0 p.p." });
  });

  it("falls back to the best other model", () => {
    const auc: Record<string, number> = { logistic: 0.8, random_forest: 0.9 };
    expect(mainModelName(["rulebook", "logistic", "random_forest"], (n) => auc[n] ?? 0)).toBe(
      "random_forest",
    );
  });
});

describe("Presentation", () => {
  const noSleep = async () => undefined;
  // The component keeps its step in the address; each test starts from the intro.
  beforeEach(() => window.history.replaceState(null, "", "/apresentacao/"));

  it("walks the script with the keyboard and the buttons", async () => {
    render(<Presentation api={new MockTpkApi(undefined, noSleep)} catalog={MOCK_CATALOG} />);
    expect(await screen.findByText("1 / 20")).toBeInTheDocument();
    fireEvent.keyDown(window, { key: "ArrowRight" });
    expect(await screen.findByText("Equilibrado pelo livro")).toBeInTheDocument();
    expect(screen.getByText("2 / 20")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Próximo" }));
    expect(screen.getByText("3 / 20")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Anterior" }));
    expect(screen.getByText("2 / 20")).toBeInTheDocument();
    fireEvent.keyDown(window, { key: "End" });
    expect(await screen.findByText("Modelo contra a regra do livro")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Próximo" })).toBeDisabled();
  });

  it("runs the live simulation at the simulator step", async () => {
    render(<Presentation api={new MockTpkApi(undefined, noSleep)} catalog={MOCK_CATALOG} />);
    await screen.findByText("1 / 20");
    for (let i = 0; i < 4; i++) fireEvent.keyDown(window, { key: "ArrowRight" });
    expect(await screen.findByText(/\d+(–\d+)?% · \d+ ms/)).toBeInTheDocument();
  });
});
