import type { Catalog, ThreatPick } from "../api/types";
import { cn } from "../shared/cn";
import { Mark } from "../shared/Mark";
import { elementColor, ThreatPortrait } from "../shared/Portrait";
import { elementLabel } from "./ThreatRoster";

interface ThreatSideProps {
  catalog: Catalog;
  threats: ThreatPick[];
  spot: string | null;
  onRemove: (id: string) => void;
}

/** Player 2: the threat under the pointer (else the last one picked) big, the picks below it. */
export function ThreatSide({ catalog, threats, spot, onRemove }: ThreatSideProps) {
  const shownId = spot ?? threats.at(-1)?.id;
  const shown = catalog.threats.find((t) => t.id === shownId);
  return (
    <section
      aria-label="Ameaças do combate"
      className="@container flex min-h-0 flex-col gap-3 lg:items-end"
    >
      {shown ? (
        <div
          key={shown.id}
          className="w-full max-lg:hidden animate-step-in-right motion-reduce:animate-none"
        >
          <ThreatPortrait
            id={shown.id}
            element={shown.element}
            portrait={shown.portrait}
            className="scratched aspect-[4/5] w-full border border-hairline lg:ml-auto lg:max-w-[var(--hero-portrait)]"
          />
          <h2 className="mt-3 text-right font-display text-[clamp(22px,13cqi,52px)] break-normal [overflow-wrap:normal] leading-[0.95] font-black tracking-[-0.02em] uppercase">
            {shown.label}
          </h2>
          <p className="mt-1 flex items-center justify-end gap-2 font-mono text-small text-muted">
            <span
              className="size-2.5 rotate-45"
              style={{ background: elementColor(shown.element) }}
              aria-hidden="true"
            />
            {elementLabel(shown.element)} · VD {shown.challenge_value}
          </p>
        </div>
      ) : (
        <div className="grid aspect-[4/5] w-full place-items-center border border-dashed border-line-strong text-muted lg:max-w-[var(--hero-portrait)]">
          <Mark className="size-1/3 text-accent opacity-50" />
        </div>
      )}
      <ul className="flex flex-wrap justify-end gap-1" aria-label="Ameaças escolhidas">
        {threats.map((pick) => {
          const threat = catalog.threats.find((t) => t.id === pick.id);
          return (
            <li key={pick.id}>
              <button
                type="button"
                className={cn(
                  "relative block size-12 cursor-pointer border border-hairline p-0 transition-[border-color,transform] duration-150 hover:border-danger active:translate-y-px",
                  shownId === pick.id && "border-danger",
                )}
                onClick={() => onRemove(pick.id)}
                aria-label={`Tirar uma ${threat?.label ?? pick.id} (${pick.count})`}
              >
                <ThreatPortrait
                  id={pick.id}
                  element={threat?.element}
                  portrait={threat?.portrait}
                />
                <span
                  className="absolute top-0 right-0 grid h-5 min-w-5 place-items-center bg-accent px-1 font-mono text-[12px] font-semibold text-white"
                  aria-hidden="true"
                >
                  {pick.count}
                </span>
              </button>
            </li>
          );
        })}
      </ul>
    </section>
  );
}
