import { useId } from "react";
import { cn } from "./cn";
import { ELEMENT_LABELS } from "./labels";
import { elementColor } from "./Portrait";

// An original sigil-like mark: a diamond, a ring and a stroke through it. Drawn for this
// project; it does not copy the Ordem logo or the rulebook's sigils.
export function Mark({ className }: { className?: string }) {
  return (
    <svg className={className} viewBox="0 0 24 24" aria-hidden="true">
      <path
        d="M12 1.5 22.5 12 12 22.5 1.5 12z"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.6"
      />
      <circle cx="12" cy="12" r="3.6" fill="none" stroke="currentColor" strokeWidth="1.6" />
      <path d="M12 5v3.2M12 15.8V19" stroke="currentColor" strokeWidth="1.6" />
    </svg>
  );
}

/** A divider: a hairline either side of the mark, the way the book closes a section. */
export function SigilRule({ className }: { className?: string }) {
  return (
    <span className={cn("flex items-center gap-2 text-danger/70", className)} aria-hidden="true">
      <span className="h-px flex-1 bg-gradient-to-r from-transparent to-current" />
      <Mark className="size-3 flex-none" />
      <span className="h-px flex-1 bg-gradient-to-l from-transparent to-current" />
    </span>
  );
}

/**
 * A circle drawn in chalk around its parent: one full stroke and one broken inner stroke,
 * roughened by an SVG turbulence filter. The parent sets the size and the colour.
 */
export function ChalkRing({ className }: { className?: string }) {
  // a url(#id) reference must not carry the colons useId puts in an id
  const filter = `chalk-${useId().replace(/[^a-zA-Z0-9]/g, "")}`;
  return (
    <svg
      viewBox="0 0 100 100"
      className={cn("pointer-events-none absolute inset-0 size-full overflow-visible", className)}
      aria-hidden="true"
    >
      <filter id={filter} x="-10%" y="-10%" width="120%" height="120%">
        <feTurbulence type="fractalNoise" baseFrequency="0.9" numOctaves="2" seed="3" />
        <feDisplacementMap in="SourceGraphic" scale="1.6" />
      </filter>
      <g
        fill="none"
        stroke="currentColor"
        filter={`url(#${filter})`}
        vectorEffect="non-scaling-stroke"
      >
        <circle cx="50" cy="50" r="48" strokeWidth="1.1" opacity="0.9" />
        <circle
          cx="50"
          cy="50"
          r="44.5"
          strokeWidth="0.6"
          strokeDasharray="38 6 22 9 54 5"
          opacity="0.55"
        />
      </g>
    </svg>
  );
}

/**
 * The element's official symbol from the wiki (docs/creditos-artes.md), painted in the
 * element's colour through a mask; a threat with no element gets a plain ring.
 * `<ElementIcon element="blood" className="size-4" />`
 */
export function ElementIcon({
  element,
  className,
}: {
  element?: string | null;
  className?: string;
}) {
  const known = element && element in ELEMENT_LABELS;
  const color = elementColor(element);
  if (!known)
    return (
      <span
        className={cn("inline-block rounded-full border-[1.5px]", className)}
        style={{ borderColor: color }}
        aria-hidden="true"
      />
    );
  const mask = `url(/art/elements/${element}.webp) center / contain no-repeat`;
  return (
    <span
      className={cn("inline-block", className)}
      style={{ background: color, mask, WebkitMask: mask }}
      aria-hidden="true"
    />
  );
}
