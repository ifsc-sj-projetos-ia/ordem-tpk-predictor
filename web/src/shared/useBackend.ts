import { useQuery } from "@tanstack/react-query";
import { apiMode, resolveApi } from "../api";
import type { Catalog, TpkApi } from "../api/types";

export type Backend =
  | { status: "loading" }
  | { status: "ready"; api: TpkApi; catalog: Catalog }
  | { status: "error"; retry: () => void };

/** Picks the client (real or fixtures) and loads the catalog every screen starts from. */
export function useBackend(): Backend {
  const client = useQuery({
    queryKey: ["api-client"],
    queryFn: () => resolveApi(apiMode(import.meta.env)),
    staleTime: Infinity,
  });
  const api = client.data;
  const catalog = useQuery({
    queryKey: ["catalog", api?.mocked],
    queryFn: () => api!.catalog(),
    enabled: api !== undefined,
    staleTime: Infinity,
  });
  if (api && catalog.data) return { status: "ready", api, catalog: catalog.data };
  if (client.isError || catalog.isError)
    return {
      status: "error",
      retry: () => void (client.isError ? client.refetch() : catalog.refetch()),
    };
  return { status: "loading" };
}
