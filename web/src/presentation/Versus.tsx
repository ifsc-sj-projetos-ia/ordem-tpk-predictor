import type { Catalog, PresentationEncounter } from "../api/types";
import { cn } from "../shared/cn";
import { AgentPortrait, ThreatPortrait } from "../shared/Portrait";

// The versus screen of a scripted fight: the party's portraits on the left, the threats' on the
// right, a VS sigil between them. Full size on the lineup step, then a strip over the reveal.

/** An original VS mark: two blades crossing inside a broken ring. */
function VsSigil({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 120 120" className={cn("text-danger", className)} aria-hidden="true">
      <g fill="none" stroke="currentColor" strokeWidth="3">
        <path d="M60 6a54 54 0 0 1 54 54M60 114A54 54 0 0 1 6 60" />
        <path d="M24 96 96 24M24 24l72 72" strokeWidth="2" opacity="0.5" />
        <path d="M60 30 90 60 60 90 30 60z" fill="var(--bg)" />
      </g>
      <text
        x="60"
        y="69"
        textAnchor="middle"
        fill="currentColor"
        className="font-display"
        fontSize="26"
        fontWeight="900"
      >
        VS
      </text>
    </svg>
  );
}

export function Versus({
  catalog,
  encounter,
  compact,
}: {
  catalog: Catalog;
  encounter: PresentationEncounter;
  compact: boolean;
}) {
  const tile = compact
    ? "w-[clamp(48px,6.5vh,84px)] flex-none"
    : "min-w-0 flex-1 max-w-[clamp(96px,22vh,240px)]";
  const name = cn(
    "mt-1 line-clamp-2 font-display leading-tight font-black uppercase",
    compact ? "sr-only" : "text-[max(16px,1.9vh)]",
  );
  return (
    <div
      className={cn(
        "grid grid-cols-[minmax(0,1fr)_auto_minmax(0,1fr)] items-center gap-[var(--gutter)]",
        !compact && "min-h-[46vh] animate-step-in motion-reduce:animate-none",
      )}
    >
      <ul className="flex justify-end gap-2" aria-label="Grupo">
        {encounter.party.map((agent, i) => (
          <li key={`${agent.name}-${i}`} className={tile}>
            <AgentPortrait
              cls={agent.class}
              portrait={agent.portrait}
              className="scratched border border-hairline"
            />
            <span className={name}>{agent.name}</span>
            <span className="sr-only">
              {catalog.classes.find((c) => c.id === agent.class)?.label}, NEX {agent.nex}
            </span>
          </li>
        ))}
      </ul>
      <VsSigil
        className={compact ? "size-[clamp(48px,7vh,88px)]" : "size-[clamp(120px,22vh,260px)]"}
      />
      <ul className="flex gap-2" aria-label="Ameaças">
        {encounter.threats.map((pick) => {
          const threat = catalog.threats.find((t) => t.id === pick.id);
          return (
            <li key={pick.id} className={cn("relative", tile)}>
              <ThreatPortrait
                id={pick.id}
                element={threat?.element}
                portrait={threat?.portrait}
                className="scratched border border-hairline"
              />
              {pick.count > 1 && (
                <span className="absolute top-0 right-0 bg-accent px-1.5 font-mono text-[max(14px,1.8vh)] font-semibold text-white">
                  {pick.count}×
                </span>
              )}
              <span className={name}>{threat?.label ?? pick.id}</span>
            </li>
          );
        })}
      </ul>
    </div>
  );
}
