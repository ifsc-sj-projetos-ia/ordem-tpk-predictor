import { describe, expect, it } from "vitest";
import {
  formatCount,
  formatElapsed,
  formatInterval,
  formatPercent,
  formatPoints,
  perHundred,
} from "./format";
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

  it("reads a probability as combats out of 100", () => {
    expect(perHundred(0.18)).toBe("18 em 100 combates");
    expect(perHundred(0.001)).toBe("Menos de 1 em 100 combates");
    expect(perHundred(0.125)).toBe("13 em 100 combates");
    expect(perHundred(0.996)).toBe("Mais de 99 em 100 combates");
    expect(perHundred(1)).toBe("100 em 100 combates");
  });

  it("formats intervals, times and points", () => {
    expect(formatInterval(0.152, 0.194)).toBe("15–19%");
    expect(formatInterval(0.996, 1)).toBe("100%");
    expect(formatElapsed(140.4)).toBe("140 ms");
    expect(formatElapsed(2340)).toBe("2,3 s");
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
