import * as ToggleGroup from "@radix-ui/react-toggle-group";
import { Minus, Plus } from "lucide-react";
import type { ReactNode } from "react";
import type { VerdictId } from "../api/types";
import { cn } from "./cn";

// Small parts shared by both screens, as Tailwind classes on the tasteskill tokens.

/** Uppercase tracked micro-label: the brief's Ordem dossier look. */
export const micro = "text-label font-medium uppercase tracking-[0.12em] text-muted";

const verdictText: Record<VerdictId, string> = {
  calm: "text-muted",
  tense: "text-ink",
  dangerous: "text-danger",
  deadly: "text-danger",
};

/** Calm and tense read in ink, dangerous and deadly in the one red. */
export const verdictTextClass = (id?: VerdictId) => (id ? verdictText[id] : "text-ink");

const pressable = "active:enabled:translate-y-px active:enabled:scale-[.985]";

const chipClass = cn(
  "h-8 min-w-9 cursor-pointer rounded-sm border border-line-strong bg-transparent px-2 font-mono text-label text-ink transition-colors duration-150 hover:border-ink max-sm:h-11 max-sm:min-w-11",
  "data-[state=on]:border-ink data-[state=on]:bg-ink data-[state=on]:text-bg",
  pressable,
);

/** NEX levels as a single-choice chip row (Radix ToggleGroup: arrow keys move between chips). */
export function NexChips({
  levels,
  current,
  onPick,
  label,
  className,
}: {
  levels: number[];
  current: number | null;
  onPick: (nex: number) => void;
  label: string;
  className?: string;
}) {
  return (
    <ToggleGroup.Root
      type="single"
      value={current === null ? "" : String(current)}
      onValueChange={(value) => value && onPick(Number(value))}
      aria-label={label}
      className={cn("flex flex-wrap items-center gap-1", className)}
    >
      {levels.map((level) => (
        <ToggleGroup.Item
          key={level}
          value={String(level)}
          className={chipClass}
          aria-label={`NEX ${level}%`}
        >
          {level}
        </ToggleGroup.Item>
      ))}
    </ToggleGroup.Root>
  );
}

/** − n + with named buttons; the value is read out when it changes. */
export function Stepper({
  value,
  onChange,
  min = 0,
  max,
  decreaseLabel,
  increaseLabel,
  invalid,
  emphasis,
}: {
  value: number;
  onChange: (value: number) => void;
  min?: number;
  max: number;
  decreaseLabel: string;
  increaseLabel: string;
  invalid?: boolean;
  emphasis?: boolean;
}) {
  const button = cn(
    "grid size-8 cursor-pointer place-items-center bg-transparent text-ink transition-colors duration-150 hover:enabled:bg-ink/10 disabled:cursor-default disabled:text-ink/30 max-sm:size-11",
    pressable,
  );
  return (
    <span
      className={cn(
        "inline-flex flex-none items-center rounded-sm border",
        invalid ? "border-danger" : "border-line-strong",
      )}
    >
      <button
        type="button"
        className={button}
        onClick={() => onChange(value - 1)}
        disabled={value <= min}
        aria-label={decreaseLabel}
      >
        <Minus className="size-3.5" aria-hidden="true" />
      </button>
      <span
        className={cn("min-w-6 text-center font-mono text-small", emphasis && "font-semibold")}
        aria-live="polite"
      >
        {value}
      </span>
      <button
        type="button"
        className={button}
        onClick={() => onChange(value + 1)}
        disabled={value >= max}
        aria-label={increaseLabel}
      >
        <Plus className="size-3.5" aria-hidden="true" />
      </button>
    </span>
  );
}

export function FieldErrors({ messages, className }: { messages: string[]; className?: string }) {
  if (!messages.length) return null;
  return (
    <>
      {messages.map((message) => (
        <p key={message} className={cn("text-small leading-snug text-danger", className)}>
          {message}
        </p>
      ))}
    </>
  );
}

/** A titled block inside a results tab: a small bold heading over a hairline, then the content. */
export function PanelBlock({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="grid gap-4">
      <h3 className="border-b border-line pb-2 text-small font-bold">{title}</h3>
      {children}
    </section>
  );
}

/** A column's head: a tracked micro title and, on the right, a count in mono. */
export function ColumnHead({
  id,
  title,
  aside,
  action,
}: {
  id?: string;
  title: string;
  aside?: string;
  action?: ReactNode;
}) {
  return (
    <div className="flex h-6 items-center justify-between gap-3">
      <h2 id={id} className="text-label font-black tracking-[0.24em] uppercase">
        {title}
      </h2>
      <span className="flex items-center gap-3">
        {action}
        {aside && <span className="font-mono text-label text-muted tabular-nums">{aside}</span>}
      </span>
    </div>
  );
}
