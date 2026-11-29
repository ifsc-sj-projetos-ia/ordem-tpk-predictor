import { HttpTpkApi } from "./http";
import { MockTpkApi } from "./mock";
import type { TpkApi } from "./types";

export type ApiMode = "mock" | "real" | "auto";

/**
 * VITE_API picks the client; unset means the real API in a production build and, in dev, the
 * real API when it answers or the fixtures when the backend is not running yet.
 */
export function apiMode(env: { VITE_API?: string; PROD: boolean }): ApiMode {
  if (env.VITE_API === "mock" || env.VITE_API === "real") return env.VITE_API;
  return env.PROD ? "real" : "auto";
}

export async function resolveApi(mode: ApiMode): Promise<TpkApi> {
  if (mode === "mock") return new MockTpkApi();
  const real = new HttpTpkApi();
  if (mode === "real") return real;
  try {
    await real.catalog();
    return real;
  } catch {
    return new MockTpkApi();
  }
}

export type * from "./types";
