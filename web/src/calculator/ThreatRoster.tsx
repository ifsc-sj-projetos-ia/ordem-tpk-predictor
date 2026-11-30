import * as ToggleGroup from "@radix-ui/react-toggle-group";
import { Minus } from "lucide-react";
import { useMemo, useRef, useState, type KeyboardEvent } from "react";
import type { Catalog, CatalogThreat, ThreatPick } from "../api/types";
import { cn } from "../shared/cn";
import { ELEMENT_LABELS } from "../shared/labels";
import { elementColor, ThreatPortrait } from "../shared/Portrait";
import { Frame } from "../shared/Frame";
import { threatTotal } from "./encounterState";
import {
  filterThreats,
  NO_ELEMENT,
  rosterElements,
  rosterOrder,
  tileMove,
  VD_BANDS,
} from "./roster";

interface ThreatRosterProps {
  catalog: Catalog;
  threats: ThreatPick[];
  onStep: (id: string, delta: 1 | -1) => void;
}

const DEFAULT_COLUMNS = 7;
const REMOVE_KEYS = new Set(["Delete", "Backspace", "-"]);

/** The grid's column count as laid out, or the desktop count where nothing is laid out. */
function columnsOf(grid: HTMLElement | null): number {
  const tracks = grid ? getComputedStyle(grid).gridTemplateColumns.split(" ").filter(Boolean) : [];
  return tracks.length > 1 ? tracks.length : DEFAULT_COLUMNS;
}

export const elementLabel = (element?: string | null) => ELEMENT_LABELS[element ?? ""] ?? "Mundano";

/**
 * The center column: every catalog threat as a portrait tile in an ornate frame. The filters stay
 * pinned on top and only the grid scrolls, so the page itself never does.
 */
export function ThreatRoster({ catalog, threats, onStep }: ThreatRosterProps) {
  const [filter, setFilter] = useState({ band: "", element: "" });
  const [focus, setFocus] = useState(0);
  // The threat last hovered, focused or tapped, named under the frame so touch sees it too.
  const [hovered, setHovered] = useState<CatalogThreat>();
  const named = hovered ?? catalog.threats.find((t) => t.id === threats.at(-1)?.id);
  const grid = useRef<HTMLUListElement>(null);
  const ordered = useMemo(() => rosterOrder(catalog.threats), [catalog.threats]);
  const visible = filterThreats(ordered, filter);
  const counts = useMemo(() => new Map(threats.map((pick) => [pick.id, pick.count])), [threats]);
  const full = threatTotal(threats) >= catalog.limits.max_threats;
  const current = Math.min(focus, Math.max(0, visible.length - 1));

  const onKey = (event: KeyboardEvent, index: number, threat: CatalogThreat) => {
    if (REMOVE_KEYS.has(event.key)) {
      event.preventDefault();
      onStep(threat.id, -1);
      return;
    }
    const next = tileMove(index, event.key, columnsOf(grid.current), visible.length);
    if (next === null) return;
    event.preventDefault();
    setFocus(next);
    grid.current?.querySelectorAll<HTMLButtonElement>("[data-tile]")[next]?.focus();
  };

  return (
    <section aria-labelledby="roster-h" className="flex min-h-0 min-w-0 flex-col gap-4">
      <Filters catalog={catalog} filter={filter} onFilter={setFilter} />
      <Frame
        id="roster-h"
        title="Catálogo"
        aside={`${visible.length}`}
        className="flex min-h-0 flex-1 flex-col p-0 sm:p-0"
      >
        {/* The scroller is a plain block around the grid: a grid that is itself the flex item
            squeezes its rows to fit, and the square tiles go flat. */}
        <div className="overflow-y-auto p-4 pt-6 [scrollbar-color:var(--line-strong)_transparent] [scrollbar-width:thin] max-lg:max-h-[70svh] lg:min-h-0 lg:flex-1">
          <ul
            ref={grid}
            className="grid grid-cols-[repeat(auto-fill,minmax(76px,1fr))] gap-1.5 sm:grid-cols-[repeat(auto-fill,minmax(clamp(88px,6.5vw,128px),1fr))]"
            aria-label="Catálogo de ameaças"
          >
            {visible.map((threat, index) => (
              <Tile
                key={threat.id}
                threat={threat}
                count={counts.get(threat.id) ?? 0}
                full={full}
                focusable={index === current}
                onAdd={() => {
                  setHovered(threat);
                  onStep(threat.id, 1);
                }}
                onRemove={() => onStep(threat.id, -1)}
                onFocus={() => {
                  setHovered(threat);
                  setFocus(index);
                }}
                onHover={() => setHovered(threat)}
                onKey={(event) => onKey(event, index, threat)}
              />
            ))}
            {visible.length === 0 && (
              <li className="col-span-full py-8 text-center text-muted">Nada neste filtro.</li>
            )}
          </ul>
        </div>
      </Frame>
      <p className="-mt-2 min-h-5 truncate text-small font-semibold" aria-hidden="true">
        {named && (
          <>
            {named.label}{" "}
            <span className="font-mono font-normal text-muted">VD {named.challenge_value}</span>
          </>
        )}
      </p>
    </section>
  );
}

interface TileProps {
  threat: CatalogThreat;
  count: number;
  full: boolean;
  focusable: boolean;
  onAdd: () => void;
  onRemove: () => void;
  onFocus: () => void;
  onHover: () => void;
  onKey: (event: KeyboardEvent) => void;
}

function Tile({
  threat,
  count,
  full,
  focusable,
  onAdd,
  onRemove,
  onFocus,
  onHover,
  onKey,
}: TileProps) {
  const picked = count > 0;
  const label = `Adicionar ${threat.label}, VD ${threat.challenge_value}${picked ? `, ${count} no combate` : ""}`;
  return (
    <li className="group relative">
      <button
        type="button"
        data-tile
        tabIndex={focusable ? 0 : -1}
        className={cn(
          "relative block w-full cursor-pointer overflow-hidden border-0 bg-void p-0 outline-offset-2 transition-[transform,box-shadow,filter] duration-150 ease-kit",
          "pointer-fine:hover:z-10 pointer-fine:hover:-translate-y-0.5 pointer-fine:hover:shadow-[0_0_24px_var(--haze)] focus-visible:z-10",
          "active:translate-y-px active:scale-[.985]",
          full && !picked && "opacity-45 saturate-50",
        )}
        aria-label={label}
        aria-disabled={full || undefined}
        onClick={onAdd}
        onContextMenu={(event) => {
          event.preventDefault();
          onRemove();
        }}
        onFocus={onFocus}
        onPointerEnter={onHover}
        onKeyDown={onKey}
      >
        <ThreatPortrait
          id={threat.id}
          element={threat.element}
          portrait={threat.portrait}
          className="scratched transition-transform duration-200 group-hover:scale-[1.03]"
        />
        {/* The tile's edge as an overlay: picked, hovered and focused tiles light it red. */}
        <span
          className={cn(
            "pointer-events-none absolute inset-0 z-10 ring-inset group-hover:ring-2 group-hover:ring-danger group-has-focus-visible:ring-2 group-has-focus-visible:ring-danger",
            picked ? "ring-2 ring-danger" : "ring-1 ring-hairline",
          )}
          aria-hidden="true"
        />
        <span
          className="absolute top-0 left-0 size-3.5 [clip-path:polygon(0_0,100%_0,0_100%)]"
          style={{ background: elementColor(threat.element) }}
          aria-hidden="true"
        />
        <span
          className="absolute bottom-1 left-1 bg-black px-1 font-mono text-[11px] leading-4 text-[#e9e2d2] tabular-nums"
          aria-hidden="true"
        >
          {threat.challenge_value}
        </span>
        <span
          className="absolute inset-x-0 bottom-0 truncate bg-accent px-1 py-0.5 text-[11px] font-bold tracking-wide text-white uppercase opacity-0 transition-opacity duration-150 group-hover:opacity-100 group-focus-within:opacity-100"
          aria-hidden="true"
        >
          {threat.label}
        </span>
        {picked && (
          <span
            className="absolute top-1 right-1 grid h-5 min-w-5 place-items-center bg-accent px-1 font-mono text-[12px] font-semibold text-white"
            aria-hidden="true"
          >
            {count}
          </span>
        )}
      </button>
      {picked && (
        <button
          type="button"
          tabIndex={-1}
          className="absolute -right-1.5 -bottom-1.5 z-20 grid size-6 cursor-pointer place-items-center border border-danger bg-bg text-ink transition-colors hover:bg-accent hover:text-white max-sm:size-8"
          aria-label={`Tirar uma ${threat.label}`}
          onClick={onRemove}
        >
          <Minus className="size-3" aria-hidden="true" />
        </button>
      )}
    </li>
  );
}

const chip = cn(
  "inline-flex h-8 cursor-pointer items-center gap-1.5 border border-transparent bg-transparent px-2.5 text-label font-semibold tracking-[0.08em] text-ink/75 uppercase transition-colors duration-150 hover:text-ink max-sm:h-11",
  "data-[state=on]:border-danger data-[state=on]:text-ink",
  "active:translate-y-px",
);

function Filters({
  catalog,
  filter,
  onFilter,
}: {
  catalog: Catalog;
  filter: { band: string; element: string };
  onFilter: (filter: { band: string; element: string }) => void;
}) {
  return (
    <div className="flex min-h-8 flex-wrap items-center gap-x-6 gap-y-1">
      <ToggleGroup.Root
        type="single"
        value={filter.band}
        onValueChange={(band) => onFilter({ ...filter, band })}
        aria-label="Filtrar por VD"
        className="flex flex-wrap"
      >
        {VD_BANDS.map((band) => (
          <ToggleGroup.Item key={band.id} value={band.id} className={chip}>
            {band.label}
          </ToggleGroup.Item>
        ))}
      </ToggleGroup.Root>
      <ToggleGroup.Root
        type="single"
        value={filter.element}
        onValueChange={(element) => onFilter({ ...filter, element })}
        aria-label="Filtrar por elemento"
        className="flex flex-wrap"
      >
        {rosterElements(catalog.threats).map((element) => (
          <ToggleGroup.Item
            key={element}
            value={element}
            className={chip}
            aria-label={elementLabel(element === NO_ELEMENT ? null : element)}
            title={elementLabel(element === NO_ELEMENT ? null : element)}
          >
            <span
              className="size-2.5 rotate-45"
              style={{ background: elementColor(element) }}
              aria-hidden="true"
            />
            <span className="lg:max-xl:hidden">
              {elementLabel(element === NO_ELEMENT ? null : element)}
            </span>
          </ToggleGroup.Item>
        ))}
      </ToggleGroup.Root>
    </div>
  );
}
