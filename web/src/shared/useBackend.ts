import { useEffect, useState } from "react";
import { apiMode, resolveApi } from "../api";
import type { Catalog, TpkApi } from "../api/types";

export type Backend =
  | { status: "loading" }
  | { status: "ready"; api: TpkApi; catalog: Catalog }
  | { status: "error"; retry: () => void };

/** Picks the client (real or fixtures) and loads the catalog every screen starts from. */
export function useBackend(): Backend {
  const [attempt, setAttempt] = useState(0);
  const [backend, setBackend] = useState<Backend>({ status: "loading" });

  useEffect(() => {
    let live = true;
    const retry = () => {
      setBackend({ status: "loading" });
      setAttempt((n) => n + 1);
    };
    resolveApi(apiMode(import.meta.env))
      .then(async (api) => ({ api, catalog: await api.catalog() }))
      .then(({ api, catalog }) => live && setBackend({ status: "ready", api, catalog }))
      .catch(() => live && setBackend({ status: "error", retry }));
    return () => {
      live = false;
    };
  }, [attempt]);

  return backend;
}
