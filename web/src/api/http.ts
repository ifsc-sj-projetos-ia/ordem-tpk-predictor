import type {
  AgentSheet,
  Catalog,
  ClassId,
  Encounter,
  ModelReport,
  Prediction,
  Presets,
  Problem,
  ProblemsBody,
  RandomEncounter,
  RandomRequest,
  Simulation,
  SimulationRequest,
  Sweep,
  SweepRequest,
  TpkApi,
} from "./types";

export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly path: string,
  ) {
    super(`request to ${path} failed with HTTP ${status}; expected 2xx`);
  }
}

/** A 422 with the field problems, for the endpoints that cannot answer them inline. */
export class ProblemsError extends Error {
  constructor(
    readonly path: string,
    readonly problems: Problem[],
  ) {
    super(`request to ${path} was refused with ${problems.length} problems; expected a valid body`);
  }
}

type Fetcher = typeof fetch;

const PREDICT = "/encounter/predict";

/** The Python backend, reached on the same origin under /api (Vite proxies it in dev). */
export class HttpTpkApi implements TpkApi {
  readonly mocked = false;

  constructor(
    private readonly fetcher: Fetcher = (...args) => fetch(...args),
    private readonly base = "/api",
  ) {}

  private async request<T>(path: string, body?: unknown, signal?: AbortSignal): Promise<T> {
    const init: RequestInit = body === undefined ? { signal } : postJson(body, signal);
    const response = await this.fetcher(`${this.base}${path}`, init);
    if (response.status === 422) {
      const refused = (await response.json()) as ProblemsBody;
      // A refused prediction has the Prediction shape already; the form shows its problems.
      if (path === PREDICT) return refused as T;
      throw new ProblemsError(path, refused.problems);
    }
    if (!response.ok) throw new ApiError(response.status, path);
    return (await response.json()) as T;
  }

  catalog(): Promise<Catalog> {
    return this.request("/catalog");
  }

  suggestAgent(cls: ClassId, nex: number): Promise<AgentSheet> {
    return this.request("/agents/suggest", { class: cls, nex });
  }

  predict(encounter: Encounter, signal?: AbortSignal): Promise<Prediction> {
    return this.request(PREDICT, withoutPortraits(encounter), signal);
  }

  simulate(request: SimulationRequest, signal?: AbortSignal): Promise<Simulation> {
    return this.request("/encounter/simulate", withoutPortraits(request), signal);
  }

  presets(): Promise<Presets> {
    return this.request("/presets");
  }

  model(): Promise<ModelReport> {
    return this.request("/model");
  }

  sweep(request: SweepRequest, signal?: AbortSignal): Promise<Sweep> {
    return this.request("/encounter/sweep", withoutPortraits(request), signal);
  }

  randomEncounter(request: RandomRequest = {}): Promise<RandomEncounter> {
    const party = request.party && withoutPortraits({ party: request.party, threats: [] }).party;
    return this.request("/encounter/random", { ...request, ...(party ? { party } : {}) });
  }
}

/**
 * The encounter as the server takes it: a portrait is display data from the presets, and the
 * server refuses unknown fields with a 422. `withoutPortraits(e).party[0]` has no `portrait`.
 */
export function withoutPortraits<T extends Encounter>(encounter: T): T {
  const party = encounter.party.map((agent) => {
    const sheet = { ...agent };
    delete sheet.portrait;
    return sheet;
  });
  return { ...encounter, party };
}

function postJson(body: unknown, signal?: AbortSignal): RequestInit {
  return {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
    signal,
  };
}
