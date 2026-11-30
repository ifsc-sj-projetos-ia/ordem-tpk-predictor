import type { ReactNode } from "react";
import { cn } from "./cn";
import { elementGround } from "./Portrait";

// The ornate frame of the select screen: a double rule in blood red, a corner ornament of
// diamond and bars drawn for this project, and a title plate cut into the top edge.

function Corner({ className }: { className: string }) {
  return (
    <svg
      viewBox="0 0 32 32"
      className={cn("pointer-events-none absolute size-8 text-danger", className)}
      aria-hidden="true"
    >
      <g fill="none" stroke="currentColor" strokeWidth="1.5">
        <path d="M1 31V1h30" />
        <path d="M5 31V5h26" opacity="0.5" />
        <path d="M11 6 16 11 11 16 6 11z" fill="currentColor" stroke="none" />
      </g>
    </svg>
  );
}

export function Frame({
  id,
  title,
  aside,
  className,
  children,
}: {
  id: string;
  title: string;
  aside?: string;
  className?: string;
  children: ReactNode;
}) {
  return (
    <div
      className={cn(
        "relative w-full border border-accent/70 p-3 lg:w-auto shadow-[inset_0_0_0_4px_var(--bg),inset_0_0_0_5px_color-mix(in_oklab,var(--p-accent)_35%,transparent),0_0_60px_var(--haze)] sm:p-5",
        className,
      )}
      // the fibrous blood ground of the select screen, under the tiles
      style={{ background: elementGround("blood") }}
    >
      <Corner className="-top-px -left-px" />
      <Corner className="-top-px -right-px rotate-90" />
      <Corner className="-right-px -bottom-px rotate-180" />
      <Corner className="-bottom-px -left-px -rotate-90" />
      <p
        id={id}
        className="absolute -top-3 left-1/2 flex -translate-x-1/2 items-center gap-3 border border-accent/70 bg-bg px-4 py-0.5 text-label font-black tracking-[0.24em] whitespace-nowrap uppercase"
      >
        {title}
        {aside && <span className="font-mono font-medium tracking-normal text-muted">{aside}</span>}
      </p>
      {children}
    </div>
  );
}
