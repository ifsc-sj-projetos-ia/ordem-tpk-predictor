import { describe, expect, it } from "vitest";
import type { AgentSheet, Catalog, Encounter, Prediction, TpkApi } from "../api/types";
import { startingEncounter } from "./currentEncounter";

const agent = (nex: number): AgentSheet => ({
  name: "Agente 1",
  class: "combatant",
  nex,
  attributes: { agility: 2, strength: 3, intellect: 1, presence: 1, vigor: 2 },
  grades: { melee: 5 },
  weapon: "sword",
});

const catalog = {
  nex_levels: [5, 10],
  threats: [
    { id: "vd20", challenge_value: 20 },
    { id: "vd10", challenge_value: 10 },
  ],
} as unknown as Catalog;

function fakeApi(
  isValid: (encounter: Encounter) => boolean,
  inTraining: (encounter: Encounter) => boolean = () => true,
): TpkApi {
  return {
    mocked: true,
    presets: async () => ({
      parties: [
        { id: "iconic", label: "Icônica", nex: 10, party: [agent(10), agent(10)] },
        { id: "low", label: "NEX 5", nex: 5, party: [agent(5)] },
      ],
      scenarios: [
        { id: "far", label: "Longe", threats: [{ id: "vd20", count: 3 }] },
        { id: "fair", label: "Justo", threats: [{ id: "vd20", count: 1 }] },
        { id: "twin", label: "Gêmeo", threats: [{ id: "vd10", count: 2 }] },
      ],
    }),
    predict: async (encounter: Encounter): Promise<Prediction> => ({
      valid: isValid(encounter),
      problems: [],
      in_training_range: inTraining(encounter),
    }),
  } as unknown as TpkApi;
}

const ids = (e: Encounter) => e.threats.map((t) => `${t.id}x${t.count}`);

describe("startingEncounter", () => {
  it("opens on the first preset party and its fairest scenario", async () => {
    // NEX 10 ×2 vs VD 20 (gap 0) beats VD 60 (gap 40); the NEX 5 party is never used.
    const start = await startingEncounter(
      fakeApi(() => true),
      catalog,
    );
    expect(start.party.map((a) => a.nex)).toEqual([10, 10]);
    expect(ids(start)).toEqual(["vd20x1"]);
  });

  it("falls back to a drawn canon party when no scenario is valid", async () => {
    const drawn = [{ ...agent(25), name: "Lírio Tellini" }];
    const api = {
      ...fakeApi(() => false),
      randomEncounter: async () => ({ party: drawn, threats: [{ id: "vd10", count: 1 }] }),
    } as unknown as TpkApi;
    expect(await startingEncounter(api, catalog)).toEqual({ party: drawn, threats: [] });
  });

  it("skips an invalid scenario", async () => {
    const start = await startingEncounter(
      fakeApi((e) => e.threats[0]?.id === "vd20" && e.threats[0].count === 3),
      catalog,
    );
    expect(ids(start)).toEqual(["vd20x3"]);
  });

  it("breaks a fairness tie with the training range", async () => {
    const start = await startingEncounter(
      fakeApi(
        () => true,
        (e) => e.threats[0]?.id === "vd10",
      ),
      catalog,
    );
    expect(ids(start)).toEqual(["vd10x2"]);
  });

  it("keeps a fairer scenario outside training over a less fair one inside", async () => {
    const start = await startingEncounter(
      fakeApi(
        () => true,
        (e) => e.threats[0]?.count === 3,
      ),
      catalog,
    );
    expect(ids(start)).toEqual(["vd20x1"]);
  });
});
