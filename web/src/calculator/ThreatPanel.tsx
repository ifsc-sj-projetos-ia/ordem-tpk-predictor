import { Search, X } from "lucide-react";
import { useMemo, useState } from "react";
import type { Catalog, CatalogThreat, Problem, ThreatPick } from "../api/types";
import { cn } from "../shared/cn";
import { ELEMENT_LABELS } from "../shared/labels";
import { ElementDot, FieldErrors, Panel, PanelHead, Stepper } from "../shared/ui";
import { threatTotal } from "./encounterState";
import { messagesUnder } from "./problems";

interface ThreatPanelProps {
  catalog: Catalog;
  threats: ThreatPick[];
  problems: Problem[];
  onCount: (id: string, count: number) => void;
}

/** Lowercase without accents, so "zumbi sangue" finds "Zumbi de Sangue" and "vd 40" finds VD 40. */
export function searchKey(text: string): string {
  return text.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();
}

export function matchesThreat(threat: CatalogThreat, query: string): boolean {
  const words = searchKey(query).split(/\s+/).filter(Boolean);
  const element = ELEMENT_LABELS[threat.element ?? ""] ?? "";
  const haystack = searchKey(`${threat.label} vd ${threat.challenge_value} ${element}`);
  return words.every((word) => haystack.includes(word));
}

export function ThreatPanel({ catalog, threats, problems, onCount }: ThreatPanelProps) {
  const [query, setQuery] = useState("");
  const total = threatTotal(threats);
  const max = catalog.limits.max_threats;
  const counts = useMemo(() => new Map(threats.map((pick) => [pick.id, pick.count])), [threats]);
  const visible = catalog.threats.filter((threat) => matchesThreat(threat, query));

  return (
    <Panel
      aria-labelledby="threats-h"
      className="sm:col-[1/span_6] sm:row-start-3 xl:col-[5/span_4] xl:row-start-2"
    >
      <PanelHead
        id="threats-h"
        label="Ameaças"
        aside={
          <span className="font-mono text-label text-muted">
            {total}/{max}
          </span>
        }
      />
      {threats.length > 0 && (
        <ul className="flex flex-wrap gap-2" aria-label="Ameaças escolhidas">
          {threats.map((pick) => {
            const threat = catalog.threats.find((t) => t.id === pick.id);
            const label = threat?.label ?? pick.id;
            return (
              <li key={pick.id}>
                <button
                  type="button"
                  className="inline-flex min-h-8 cursor-pointer items-center gap-2 rounded-sm border border-line-strong bg-bg pr-2 pl-3 text-small text-ink transition-colors duration-150 hover:border-ink"
                  onClick={() => onCount(pick.id, 0)}
                  aria-label={`Tirar ${label}`}
                >
                  <ElementDot element={threat?.element} />
                  <span className="font-mono">{pick.count}×</span> {label}
                  <X className="size-3 text-muted" aria-hidden="true" />
                </button>
              </li>
            );
          })}
        </ul>
      )}
      <FieldErrors messages={messagesUnder(problems, "threats")} />
      <label className="flex h-[var(--btn-h)] flex-none items-center gap-2 rounded-sm border border-line-strong bg-bg px-3 text-muted transition-colors duration-150 focus-within:border-accent">
        <span className="sr-only">Buscar ameaça</span>
        <Search className="size-4 flex-none" aria-hidden="true" />
        <input
          type="search"
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          placeholder="Buscar por nome, VD ou elemento"
          autoComplete="off"
          className="h-full min-w-0 flex-1 border-0 bg-transparent text-body text-ink placeholder:text-muted"
        />
      </label>
      <ul
        className="-mx-2 min-h-0 overflow-y-auto max-xl:overflow-visible"
        aria-label="Catálogo de ameaças"
      >
        {visible.map((threat) => (
          <ThreatRow
            key={threat.id}
            threat={threat}
            count={counts.get(threat.id) ?? 0}
            full={total >= max}
            onCount={(count) => onCount(threat.id, count)}
          />
        ))}
        {visible.length === 0 && (
          <li className="px-2 py-4 text-muted">Nenhuma ameaça com esse nome.</li>
        )}
      </ul>
    </Panel>
  );
}

interface ThreatRowProps {
  threat: CatalogThreat;
  count: number;
  full: boolean;
  onCount: (count: number) => void;
}

function ThreatRow({ threat, count, full, onCount }: ThreatRowProps) {
  const picked = count > 0;
  return (
    <li className="grid grid-cols-[auto_minmax(0,1fr)_auto] items-center gap-x-3 gap-y-2 border-b border-hairline p-2 [grid-template-areas:'dot_name_name'_'._vd_stepper'] last:border-b-0 sm:grid-cols-[auto_minmax(0,1fr)_auto_auto] sm:[grid-template-areas:'dot_name_vd_stepper']">
      <ElementDot element={threat.element} className="[grid-area:dot]" />
      <span className="line-clamp-2 leading-snug [grid-area:name]">{threat.label}</span>
      <span
        className={cn(
          "justify-self-start rounded-sm border px-2 py-0.5 font-mono text-label [grid-area:vd]",
          picked ? "border-line-strong text-ink" : "border-hairline text-muted",
        )}
      >
        VD {threat.challenge_value}
      </span>
      <span className="[grid-area:stepper]">
        <Stepper
          value={count}
          max={full ? count : Number.POSITIVE_INFINITY}
          onChange={onCount}
          decreaseLabel={`Menos uma ${threat.label}`}
          increaseLabel={`Mais uma ${threat.label}`}
          emphasis={picked}
        />
      </span>
    </li>
  );
}
