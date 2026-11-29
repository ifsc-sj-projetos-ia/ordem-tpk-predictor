import type {
  AgentSheet,
  Catalog,
  ClassId,
  Encounter,
  Prediction,
  PresentationScript,
  Presets,
  Simulation,
  SimulationRequest,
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

type Fetcher = typeof fetch;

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
    // 422 still carries a Prediction with problems, which the form shows next to the fields.
    if (!response.ok && response.status !== 422) throw new ApiError(response.status, path);
    return (await response.json()) as T;
  }

  catalog(): Promise<Catalog> {
    return this.request("/catalog");
  }

  suggestAgent(cls: ClassId, nex: number): Promise<AgentSheet> {
    return this.request("/agents/suggest", { class: cls, nex });
  }

  predict(encounter: Encounter, signal?: AbortSignal): Promise<Prediction> {
    return this.request("/encounter/predict", encounter, signal);
  }

  simulate(request: SimulationRequest, signal?: AbortSignal): Promise<Simulation> {
    return this.request("/encounter/simulate", request, signal);
  }

  presentation(): Promise<PresentationScript> {
    return this.request("/presentation");
  }

  presets(): Promise<Presets> {
    return this.request("/presets");
  }
}

function postJson(body: unknown, signal?: AbortSignal): RequestInit {
  return {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
    signal,
  };
}
