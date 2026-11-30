import { fireEvent, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { MockTpkApi } from "../api/mock";
import { renderScreen } from "../test-render";
import { MOCK_CATALOG } from "../api/mockCatalog";
import { Presentation } from "./PresentationPage";
import { buildSteps, isRevealed, keyDelta, moveStep, stepFromHash, stepHash } from "./steps";

describe("steps", () => {
  const steps = buildSteps(3);

  it("has an intro, seven steps per encounter and the metrics", () => {
    expect(steps).toHaveLength(1 + 3 * 7 + 1);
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

describe("Presentation", () => {
  const noSleep = async () => undefined;

  it("walks the script with the keyboard and the buttons", async () => {
    renderScreen(<Presentation api={new MockTpkApi(undefined, noSleep)} catalog={MOCK_CATALOG} />);
    expect(await screen.findByText("1 / 23")).toBeInTheDocument();
    fireEvent.keyDown(window, { key: "ArrowRight" });
    expect(await screen.findByText("Equilibrado pelo livro")).toBeInTheDocument();
    expect(screen.getByText("2 / 23")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Próximo" }));
    expect(screen.getByText("3 / 23")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Anterior" }));
    expect(screen.getByText("2 / 23")).toBeInTheDocument();
    fireEvent.keyDown(window, { key: "End" });
    expect(await screen.findByText("Modelo contra a regra do livro")).toBeInTheDocument();
    expect(screen.getByRole("columnheader", { name: "Modelo treinado" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Próximo" })).toBeDisabled();
  });

  it("runs the live simulation at the simulator step", async () => {
    renderScreen(<Presentation api={new MockTpkApi(undefined, noSleep)} catalog={MOCK_CATALOG} />);
    await screen.findByText("1 / 23");
    for (let i = 0; i < 4; i++) fireEvent.keyDown(window, { key: "ArrowRight" });
    expect(await screen.findByText(/\d+(–\d+)?% · 1\.000 combates/)).toBeInTheDocument();
  });

  it("shows what weighed in the model's number at the chart step", async () => {
    renderScreen(<Presentation api={new MockTpkApi(undefined, noSleep)} catalog={MOCK_CATALOG} />);
    await screen.findByText("1 / 23");
    for (let i = 0; i < 5; i++) fireEvent.keyDown(window, { key: "ArrowRight" });
    expect(screen.getByText("6 / 23")).toBeInTheDocument();
    const table = await screen.findByRole("table", { name: /Contribuição de cada fator/ });
    expect(within(table).getAllByRole("row").length).toBeGreaterThan(2);
  });
});
