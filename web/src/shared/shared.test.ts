import { describe, expect, it } from "vitest";
import { formatCount, formatInterval, formatPercent, formatPoints } from "./format";
import { FEATURE_SHORT } from "./labels";
import { verdictFor } from "./risk";
import { rememberTheme, storedTheme } from "./theme";

describe("verdictFor", () => {
  it.each([
    [0, "calm", "Tranquilo"],
    [0.049, "calm", "Tranquilo"],
    [0.05, "tense", "Tenso"],
    [0.149, "tense", "Tenso"],
    [0.15, "dangerous", "Perigoso"],
    [0.349, "dangerous", "Perigoso"],
    [0.35, "deadly", "Mortal"],
    [1, "deadly", "Mortal"],
  ])("maps %f to %s", (probability, id, label) => {
    expect(verdictFor(probability)).toEqual({ id, label });
  });
});

describe("format", () => {
  it("writes whole percentages with honest ends", () => {
    expect(formatPercent(0.183)).toBe("18%");
    expect(formatPercent(0)).toBe("0%");
    expect(formatPercent(0.004)).toBe("<1%");
    expect(formatPercent(0.996)).toBe(">99%");
    expect(formatPercent(1)).toBe("100%");
  });

  it("uses the Brazilian thousands dot", () => {
    expect(formatCount(1000)).toBe("1.000");
  });

  it("formats intervals, times and points", () => {
    expect(formatInterval(0.152, 0.194)).toBe("15–19%");
    expect(formatInterval(0.996, 1)).toBe("100%");
    expect(formatPoints(0.041)).toBe("4,1 p.p.");
  });
});

class ThrowingStorage {
  getItem(): string | null {
    throw new Error("blocked");
  }
  setItem(): void {
    throw new Error("blocked");
  }
}

class MemoryStorage {
  private readonly items = new Map<string, string>();
  getItem(key: string): string | null {
    return this.items.get(key) ?? null;
  }
  setItem(key: string, value: string): void {
    this.items.set(key, value);
  }
}

describe("theme storage", () => {
  it("defaults to dark and survives blocked storage", () => {
    expect(storedTheme(undefined)).toBe("dark");
    expect(storedTheme(new ThrowingStorage())).toBe("dark");
    expect(() => rememberTheme(new ThrowingStorage(), "light")).not.toThrow();
  });

  it("remembers the light theme", () => {
    const storage = new MemoryStorage();
    rememberTheme(storage, "light");
    expect(storedTheme(storage)).toBe("light");
  });
});

describe("FEATURE_SHORT", () => {
  // The model's inputs, as FEATURE_COLUMNS in src/ordem_tpk/dataset/schema.py lists them.
  const FEATURE_COLUMNS = [
    "party_size",
    "nex_mean",
    "nex_min",
    "nex_sum",
    "n_combatant",
    "n_specialist",
    "n_occultist",
    "party_hit_points_total",
    "party_hit_points_min",
    "party_defense_mean",
    "party_damage_per_round_min",
    "threat_count",
    "challenge_value_sum",
    "challenge_value_max",
    "threat_hit_points_total",
    "threat_defense_max",
    "threat_damage_per_round",
    "challenge_to_nex_ratio",
    "rounds_for_threats_to_drop_party",
    "rounds_for_party_to_drop_threats",
    "party_tactics",
    "gm_tactics",
    "gm_mercy",
  ];

  it("names every feature once, in three words at most", () => {
    const names = FEATURE_COLUMNS.map((feature) => FEATURE_SHORT[feature] ?? "");
    expect(names.every(Boolean)).toBe(true);
    expect(new Set(names).size).toBe(FEATURE_COLUMNS.length);
    expect(names.filter((name) => name.split(" ").length > 3)).toEqual([]);
  });
});
