import { describe, expect, it } from "vitest";
import { ApiError, HttpTpkApi } from "./http";
import { apiMode } from "./index";
import { MockTpkApi } from "./mock";
import { suggestedSheet } from "./mockRules";
import type { Encounter } from "./types";

const noSleep = async () => undefined;
const api = () => new MockTpkApi(undefined, noSleep);

const party = (nex: number) => [
  suggestedSheet("combatant", nex, "Agente 1"),
  suggestedSheet("specialist", nex, "Agente 2"),
  suggestedSheet("occultist", nex, "Agente 3"),
];

const encounter = (nex: number, vd: number, count: number): Encounter => ({
  party: party(nex),
  threats: [{ id: `generic_vd_${vd}`, count }],
});

describe("MockTpkApi honours the contract", () => {
  it("serves a catalog with the generic threats and class weapons", async () => {
    const catalog = await api().catalog();
    expect(catalog.source).toBe("generic");
    expect(catalog.threats.map((t) => t.challenge_value)).toEqual([
      10, 20, 40, 60, 80, 100, 120, 140,
    ]);
    expect(catalog.classes.find((c) => c.id === "occultist")?.weapons).not.toContain("sword");
    expect(Math.max(...catalog.nex_levels)).toBe(50);
  });

  it("suggests legal sheets", async () => {
    const client = api();
    for (const cls of ["combatant", "specialist", "occultist"] as const)
      for (const nex of [5, 20, 50]) {
        const prediction = await client.predict({
          party: [await client.suggestAgent(cls, nex)],
          threats: [{ id: "generic_vd_10", count: 1 }],
        });
        expect(prediction.problems).toEqual([]);
      }
  });

  it("predicts a full answer for a valid encounter", async () => {
    const prediction = await api().predict(encounter(10, 20, 2));
    expect(prediction.valid).toBe(true);
    expect(prediction.book).toMatchObject({ vd_sum: 40, nex_sum: 30, label: expect.any(String) });
    const model = prediction.model!;
    expect(model.available).toBe(true);
    expect(model.p_any_death!.value).toBeGreaterThanOrEqual(model.p_tpk!.value);
    expect(model.p_tpk!.low).toBeUndefined();
    expect(model.factors!.length).toBeGreaterThan(0);
  });

  it("gets riskier with more VD", async () => {
    const client = api();
    const light = await client.predict(encounter(10, 10, 1));
    const heavy = await client.predict(encounter(10, 40, 3));
    expect(heavy.model!.p_tpk!.value).toBeGreaterThan(light.model!.p_tpk!.value);
  });

  it("returns problems with field paths for an illegal sheet", async () => {
    const bad = encounter(10, 20, 1);
    bad.party[0] = { ...bad.party[0]!, attributes: { ...bad.party[0]!.attributes, strength: 5 } };
    bad.party[2] = { ...bad.party[2]!, weapon: "sword" };
    const prediction = await api().predict(bad);
    expect(prediction.valid).toBe(false);
    const fields = prediction.problems.map((p) => p.field);
    expect(fields).toContain("party[0].attributes.strength");
    expect(fields).toContain("party[2].weapon");
  });

  it("asks for a threat when none is picked", async () => {
    const prediction = await api().predict({ party: party(10), threats: [] });
    expect(prediction.problems).toEqual([
      { field: "threats", message: "Escolha pelo menos uma ameaça." },
    ]);
  });

  it("simulates with a Wilson interval around the value", async () => {
    const result = await api().simulate({ ...encounter(25, 40, 3), n: 1000, seed: 0 });
    expect(result.n).toBe(1000);
    expect(result.elapsed_ms).toBeGreaterThan(0);
    expect(result.p_tpk.low!).toBeLessThanOrEqual(result.p_tpk.value);
    expect(result.p_tpk.high!).toBeGreaterThanOrEqual(result.p_tpk.value);
    expect(result.p_any_death.value).toBeGreaterThanOrEqual(result.p_tpk.value);
    expect(typeof result.model_disagrees).toBe("boolean");
  });

  it("simulates histograms that add up to the runs", async () => {
    const result = await api().simulate({ ...encounter(25, 40, 3), n: 1000, seed: 0 });
    const total = (rows: Array<{ count: number }>) => rows.reduce((s, r) => s + r.count, 0);
    expect(total(result.rounds_histogram!)).toBe(1000);
    expect(total(result.downed_histogram!)).toBe(1000);
    expect(result.downed_histogram!.at(-1)!.downed).toBeLessThanOrEqual(3);
  });

  it("explains a prediction with contributions, largest first", async () => {
    const { model } = await api().predict(encounter(10, 40, 3));
    expect(model?.ood_score).toBeGreaterThan(0);
    const sizes = model!.contributions!.map((c) => Math.abs(c.shap));
    expect(sizes).toEqual([...sizes].sort((a, b) => b - a));
    expect(model!.contributions![0]!.label).toEqual(expect.any(String));
  });

  it("sweeps a threat's count and the party's NEX", async () => {
    const client = api();
    const byCount = await client.sweep({
      ...encounter(10, 20, 1),
      vary: { kind: "threat_count", id: "generic_vd_20", max: 8 },
    });
    expect(byCount.points.map((p) => p.x)).toEqual([1, 2, 3, 4, 5, 6, 7, 8]);
    expect(byCount.points.at(-1)!.p_tpk).toBeGreaterThan(byCount.points[0]!.p_tpk);
    const byNex = await client.sweep({ ...encounter(10, 20, 1), vary: { kind: "nex" } });
    expect(byNex.points.map((p) => p.x)).toEqual((await client.catalog()).nex_levels);
  });

  it("reports the model against the rulebook", async () => {
    const report = await api().model();
    expect(report.metrics!.map((m) => m.model)).toEqual(["rulebook", "boosting_calibrated"]);
    expect(report.calibration!.boosting_calibrated!.length).toBeGreaterThan(0);
  });
});

describe("MockTpkApi draws random encounters", () => {
  it("draws a legal party and threats inside the limits, the same for one seed", async () => {
    const client = api();
    const drawn = await client.randomEncounter({ seed: 7 });
    expect(await client.randomEncounter({ seed: 7 })).toEqual(drawn);
    expect(drawn.surprise).toBe("none");
    expect((await client.predict(drawn)).problems).toEqual([]);
    const total = drawn.threats.reduce((sum, pick) => sum + pick.count, 0);
    expect(total).toBeGreaterThanOrEqual(1);
    expect(total).toBeLessThanOrEqual(12);
    expect((await client.randomEncounter()).party.length).toBeGreaterThan(0);
  });

  it("keeps the party it is given and prefers threats with portraits", async () => {
    const catalog = await api().catalog();
    catalog.threats[2]!.portrait = "/art/threats/x.webp";
    const client = new MockTpkApi(catalog, noSleep);
    const kept = party(5);
    const drawn = await client.randomEncounter({ seed: 1, keep_party: true, party: kept });
    expect(drawn.party).toBe(kept);
    expect(drawn.threats.map((pick) => pick.id)).toEqual([catalog.threats[2]!.id]);
  });

  it("echoes the play level and lets a sharper table lower the risk", async () => {
    const client = api();
    const drawn = await client.randomEncounter({ seed: 2, party_tactics: 15 });
    expect([drawn.party_tactics, drawn.gm_tactics]).toEqual([15, 5]);
    const fight = encounter(10, 40, 2);
    const casual = await client.predict({ ...fight, party_tactics: 2, gm_tactics: 2 });
    const sharp = await client.predict({ ...fight, party_tactics: 15, gm_tactics: 15 });
    expect(sharp.model?.p_tpk?.value).toBeLessThan(casual.model?.p_tpk?.value ?? 0);
  });
});

class RecordingFetcher {
  readonly calls: Array<{ url: string; init?: RequestInit }> = [];
  constructor(private readonly status = 200) {}
  fetch = async (url: RequestInfo | URL, init?: RequestInit): Promise<Response> => {
    this.calls.push({ url: String(url), init });
    return new Response(JSON.stringify({ ok: true }), { status: this.status });
  };
}

describe("HttpTpkApi", () => {
  it("posts JSON to the contract paths", async () => {
    const fetcher = new RecordingFetcher();
    const client = new HttpTpkApi(fetcher.fetch);
    await client.catalog();
    await client.suggestAgent("combatant", 10);
    await client.simulate({ party: [], threats: [], n: 1000, seed: 0 });
    await client.model();
    await client.sweep({ party: [], threats: [], vary: { kind: "nex" } });
    await client.randomEncounter();
    expect(fetcher.calls.map((c) => c.url)).toEqual([
      "/api/catalog",
      "/api/agents/suggest",
      "/api/encounter/simulate",
      "/api/model",
      "/api/encounter/sweep",
      "/api/encounter/random",
    ]);
    expect(fetcher.calls[5]!.init?.body).toBe("{}");
    expect(fetcher.calls[1]!.init).toMatchObject({
      method: "POST",
      body: '{"class":"combatant","nex":10}',
    });
  });

  it("leaves the display-only portrait out of what it posts", async () => {
    const fetcher = new RecordingFetcher();
    const sheet = { ...suggestedSheet("combatant", 10, "Helena"), portrait: "/art/a.webp" };
    await new HttpTpkApi(fetcher.fetch).predict({ party: [sheet], threats: [] });
    expect(String(fetcher.calls[0]!.init?.body)).not.toContain("portrait");
    expect(sheet.portrait).toBe("/art/a.webp");
    await new HttpTpkApi(fetcher.fetch).randomEncounter({ keep_party: true, party: [sheet] });
    expect(String(fetcher.calls[1]!.init?.body)).toContain('"keep_party":true');
    expect(String(fetcher.calls[1]!.init?.body)).not.toContain("portrait");
  });

  it("passes a 422 body through and throws on other errors", async () => {
    await expect(
      new HttpTpkApi(new RecordingFetcher(422).fetch).predict({ party: [], threats: [] }),
    ).resolves.toEqual({
      ok: true,
    });
    await expect(new HttpTpkApi(new RecordingFetcher(500).fetch).catalog()).rejects.toBeInstanceOf(
      ApiError,
    );
  });
});

describe("apiMode", () => {
  it("follows VITE_API, else the build mode", () => {
    expect(apiMode({ VITE_API: "mock", PROD: true })).toBe("mock");
    expect(apiMode({ VITE_API: "real", PROD: false })).toBe("real");
    expect(apiMode({ PROD: true })).toBe("real");
    expect(apiMode({ PROD: false })).toBe("auto");
  });
});
