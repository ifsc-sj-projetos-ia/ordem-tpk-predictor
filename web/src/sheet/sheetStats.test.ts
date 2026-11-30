import { describe, expect, it } from "vitest";
import { MOCK_CATALOG } from "../api/mockCatalog";
import type { AgentSheet, AttributeId, ClassId } from "../api/types";
import { sheetStats } from "./sheetStats";

function sheet(
  cls: ClassId,
  nex: number,
  attributes: Partial<Record<AttributeId, number>>,
  protection?: string,
): AgentSheet {
  return {
    name: "Teste",
    class: cls,
    nex,
    attributes: { agility: 1, strength: 1, intellect: 1, presence: 1, vigor: 1, ...attributes },
    grades: {},
    weapon: "knife",
    ...(protection ? { protection } : {}),
  };
}

// Expected values worked out by hand from configs/rules.yaml (rulebook p. 25, 29, 33, 36).
describe("sheetStats", () => {
  it("adds Vigor per level to a combatant's PV (p. 25: 20+2, then +4+2)", () => {
    expect(sheetStats(sheet("combatant", 10, { vigor: 2 }), MOCK_CATALOG).hitPoints).toBe(28);
  });

  it("gives a NEX 5% specialist with all ones 17 PV, 16 SAN and 4 PE (p. 29)", () => {
    expect(sheetStats(sheet("specialist", 5, {}), MOCK_CATALOG)).toMatchObject({
      hitPoints: 17,
      sanity: 16,
      effortPoints: 4,
    });
  });

  it("adds Presença per level to PE and nothing to SAN (occultist NEX 15%, p. 33)", () => {
    const stats = sheetStats(sheet("occultist", 15, { vigor: 2, presence: 3 }), MOCK_CATALOG);
    // PV 12+2 + 2×(2+2); SAN 20 + 2×5; PE 4+3 + 2×(4+3)
    expect(stats).toMatchObject({ hitPoints: 22, sanity: 30, effortPoints: 21 });
  });

  it("computes Defesa as 10 + AGI + protection (p. 36)", () => {
    expect(sheetStats(sheet("combatant", 5, { agility: 3 }, "light"), MOCK_CATALOG).defense).toBe(
      18,
    );
    expect(sheetStats(sheet("combatant", 5, { agility: 3 }), MOCK_CATALOG).defense).toBe(13);
  });

  it("uses the manual PV and Defesa overrides the simulator uses", () => {
    const agent = {
      ...sheet("combatant", 5, {}),
      overrides: {
        max_hit_points: { value: 40, note: "poder" },
        defense: { value: 22, note: "escudo" },
      },
    };
    expect(sheetStats(agent, MOCK_CATALOG)).toMatchObject({ hitPoints: 40, defense: 22 });
  });
});
