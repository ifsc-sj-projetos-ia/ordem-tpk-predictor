import type { Catalog, Problem, ThreatPick } from "../api/types";
import { ThreatPortrait } from "../shared/Portrait";
import { ColumnHead, FieldErrors } from "../shared/ui";
import { threatTotal } from "./encounterState";
import { messagesUnder } from "./problems";

interface PickedThreatsProps {
  catalog: Catalog;
  threats: ThreatPick[];
  problems: Problem[];
  onRemove: (id: string) => void;
}

/** The threats in this fight as small tiles with their counts; a click takes one away. */
export function PickedThreats({ catalog, threats, problems, onRemove }: PickedThreatsProps) {
  return (
    <section aria-labelledby="picked-h" className="grid gap-3">
      <ColumnHead
        id="picked-h"
        title="Ameaças"
        aside={`${threatTotal(threats)}/${catalog.limits.max_threats}`}
      />
      {threats.length === 0 ? (
        <p className="border border-dashed border-line-strong px-3 py-4 text-small text-muted">
          Clique num retrato do catálogo.
        </p>
      ) : (
        <ul className="grid grid-cols-4 gap-1.5" aria-label="Ameaças escolhidas">
          {threats.map((pick) => {
            const threat = catalog.threats.find((t) => t.id === pick.id);
            return (
              <li key={pick.id}>
                <button
                  type="button"
                  className="group relative block aspect-square w-full cursor-pointer overflow-hidden border border-hairline p-0 transition-[border-color,transform] duration-150 hover:border-danger active:translate-y-px"
                  onClick={() => onRemove(pick.id)}
                  aria-label={`Tirar uma ${threat?.label ?? pick.id} (${pick.count})`}
                  title={`${threat?.label ?? pick.id}: clique para tirar uma`}
                >
                  <ThreatPortrait
                    id={pick.id}
                    element={threat?.element}
                    portrait={threat?.portrait}
                    className="size-full"
                  />
                  <span
                    className="absolute top-0 right-0 grid h-5 min-w-5 place-items-center bg-accent px-1 font-mono text-[12px] font-semibold text-white tabular-nums"
                    aria-hidden="true"
                  >
                    {pick.count}
                  </span>
                  <span
                    className="absolute inset-0 grid place-items-center bg-black/60 text-[22px] leading-none font-bold text-white opacity-0 transition-opacity duration-150 group-hover:opacity-100 group-focus-visible:opacity-100"
                    aria-hidden="true"
                  >
                    −
                  </span>
                </button>
                <span
                  className="mt-0.5 line-clamp-2 text-[10px] leading-tight text-muted"
                  aria-hidden="true"
                >
                  {threat?.label ?? pick.id}
                </span>
              </li>
            );
          })}
        </ul>
      )}
      {threats.length > 0 && <FieldErrors messages={messagesUnder(problems, "threats")} />}
    </section>
  );
}
