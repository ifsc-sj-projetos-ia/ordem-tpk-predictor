import type { ReactNode } from "react";
import { cn } from "./cn";
import { Mark } from "./Mark";

// The catalog's frame: a thin blood rule around a ground of dried-blood fibre, the title set in
// the serif on the top edge between two sigils, and one sigil closing the bottom edge.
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
        "fibre relative w-full border border-accent/60 bg-bg/40 p-3 shadow-[inset_0_0_0_3px_var(--bg),inset_0_0_0_4px_color-mix(in_oklab,var(--p-accent)_30%,transparent),0_0_60px_var(--haze)] sm:p-5 lg:w-auto",
        className,
      )}
    >
      <p
        id={id}
        className="absolute -top-3.5 left-1/2 z-10 flex -translate-x-1/2 items-center gap-2.5 bg-bg px-3 font-display text-card leading-7 font-semibold whitespace-nowrap"
      >
        <Mark className="size-3 text-danger" />
        {title}
        {aside && <span className="figure text-body font-medium text-muted">{aside}</span>}
        <Mark className="size-3 text-danger" />
      </p>
      <span
        className="absolute -bottom-2 left-1/2 z-10 -translate-x-1/2 bg-bg px-2 text-danger"
        aria-hidden="true"
      >
        <Mark className="size-4" />
      </span>
      {children}
    </div>
  );
}
