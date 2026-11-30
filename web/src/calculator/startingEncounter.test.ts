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
  threats: [{ id: "vd20", challenge_value: 20 }],
} as unknown as Catalog;

function fakeApi(inTraining: (encounter: Encounter) => boolean): TpkApi {
  return {
    mocked: true,
    presets: async () => ({
      parties: [
        { id: "low", label: "NEX 5", nex: 5, party: [agent(5)] },
        { id: "mid", label: "NEX 10", nex: 10, party: [agent(10), agent(10)] },
      ],
      scenarios: [{ id: "one", label: "Um", threats: [{ id: "vd20", count: 1 }] }],
    }),
    predict: async (encounter: Encounter): Promise<Prediction> => ({
      valid: true,
      problems: [],
      in_training_range: inTraining(encounter),
    }),
  } as unknown as TpkApi;
}

describe("startingEncounter", () => {
  it("opens on the fairest pair the model was trained for", async () => {
    // NEX 10 ×2 vs VD 20 is the fairest pair (gap 0); the NEX 5 pair is outside training anyway.
    const start = await startingEncounter(
      fakeApi((e) => e.party[0]?.nex === 10),
      catalog,
    );
    expect(start.party.map((a) => a.nex)).toEqual([10, 10]);
  });

  it("skips a fair pair that falls outside training", async () => {
    const start = await startingEncounter(
      fakeApi((e) => e.party[0]?.nex === 5),
      catalog,
    );
    expect(start.party.map((a) => a.nex)).toEqual([5]);
  });
});
