import type { Catalog, Problem, ThreatPick } from "../api/types";
import { ThreatPortrait } from "../shared/Portrait";
import { ColumnHead, FieldErrors } from "../shared/ui";
import { threatTotal } from "./encounterState";
import { GmLevel, type GmStyle } from "./GmLevel";
import { messagesUnder } from "./problems";

interface PickedThreatsProps {
  catalog: Catalog;
  threats: ThreatPick[];
  problems: Problem[];
  onRemove: (id: string) => void;
  /** How the GM plays these threats, sealed on the panel's bottom edge. */
  gmStyle: GmStyle;
  onGmStyle: (style: GmStyle) => void;
}

/**
 * The GM's side of the table: the threats in this fight as small tiles with their counts (a
 * click takes one away), in a thin blood frame with the GM's style set on its bottom edge.
 */
export function PickedThreats(props: PickedThreatsProps) {
  const { catalog, threats, problems, onRemove } = props;
  return (
    <section
      aria-labelledby="picked-h"
      className="relative grid gap-3 border border-accent/50 bg-bg/40 p-3 pb-6 shadow-[inset_0_0_0_3px_var(--bg),inset_0_0_0_4px_color-mix(in_oklab,var(--p-accent)_25%,transparent)] max-lg:mb-3 max-lg:pb-8"
    >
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
                    className="figure absolute top-0.5 right-0.5 grid h-5 min-w-5 place-items-center rounded-full bg-accent px-1 text-[14px] leading-none text-white"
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
              </li>
            );
          })}
        </ul>
      )}
      {threats.length > 0 && <FieldErrors messages={messagesUnder(problems, "threats")} />}
      {/* half over the frame's edge, like the catalog's closing sigil */}
      <div className="absolute right-3 bottom-0 translate-y-1/2">
        <GmLevel style={props.gmStyle} onChange={props.onGmStyle} />
      </div>
    </section>
  );
}
