import * as ToggleGroup from "@radix-ui/react-toggle-group";
import { Info, Minus, Plus, type LucideIcon } from "lucide-react";
import { useId, type ReactNode } from "react";
import type { VerdictId } from "../api/types";
import { cn } from "./cn";
import { SigilRule } from "./Mark";

// Small parts shared by both screens, as Tailwind classes on the tasteskill tokens.

/** A quiet label: small, muted, in sentence case, the way the book labels a field. */
export const micro = "text-small text-muted";

const verdictText: Record<VerdictId, string> = {
  calm: "text-ink",
  tense: "text-ink",
  dangerous: "text-danger",
  deadly: "text-danger",
};

/** Calm and tense read in ink, dangerous and deadly in the one red. */
export const verdictTextClass = (id?: VerdictId) => (id ? verdictText[id] : "text-ink");

const pressable = "active:enabled:translate-y-px active:enabled:scale-[.985]";

const chipClass = cn(
  "h-8 min-w-9 cursor-pointer rounded-sm border border-line-strong bg-transparent px-2 text-small text-ink transition-colors duration-150 hover:border-ink max-sm:h-11 max-sm:min-w-11",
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
          className={cn(chipClass, "figure")}
          aria-label={`NEX ${level}%`}
        >
          {level}
        </ToggleGroup.Item>
      ))}
    </ToggleGroup.Root>
  );
}

/**
 * Several choices as a chip row (Radix ToggleGroup, multiple): each chip is pressed or not.
 * A chip that is on stays clickable even when `disabled` says it no longer fits, so it can go.
 */
export function ToggleChips({
  options,
  value,
  onChange,
  label,
  invalid,
}: {
  /** `label` is read out and shown on hover; `short`, when given, is what the chip shows. */
  options: Array<{
    id: string;
    label: string;
    short?: string;
    icon?: ReactNode;
    disabled?: boolean;
  }>;
  value: string[];
  onChange: (ids: string[]) => void;
  label: string;
  invalid?: boolean;
}) {
  return (
    <ToggleGroup.Root
      type="multiple"
      value={value}
      onValueChange={onChange}
      aria-label={label}
      className="flex flex-wrap items-center gap-1"
    >
      {options.map((option) => (
        <ToggleGroup.Item
          key={option.id}
          value={option.id}
          aria-label={option.label}
          title={option.label}
          disabled={option.disabled && !value.includes(option.id)}
          className={cn(
            chipClass,
            "inline-flex items-center gap-1 disabled:cursor-default disabled:opacity-35",
            invalid && value.includes(option.id) && "data-[state=on]:border-danger",
          )}
        >
          {option.icon}
          <span aria-hidden="true">{option.short ?? option.label}</span>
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
        className={cn("figure min-w-6 text-center text-body", emphasis && "font-bold")}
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

/**
 * An icon and a short word for the eye, the full label for a screen reader and a tooltip.
 * `<IconText icon={BookOpen} label="Livro: Fácil" short="Fácil" />`
 */
export function IconText({
  icon: Icon,
  label,
  short,
  className,
}: {
  icon: LucideIcon;
  label: string;
  short?: ReactNode;
  className?: string;
}) {
  return (
    <span className={cn("inline-flex items-center gap-1.5", className)} title={label}>
      <span className="sr-only">{label}</span>
      <Icon className="size-[1.1em] flex-none" strokeWidth={1.6} aria-hidden="true" />
      {short !== undefined && <span aria-hidden="true">{short}</span>}
    </span>
  );
}

/** An info mark (or `children`) that shows a short tooltip on hover and on focus. */
export function Hint({
  label,
  text,
  children,
}: {
  label: string;
  text: string;
  children?: ReactNode;
}) {
  const tipId = useId();
  return (
    <span className="group relative inline-flex">
      <span
        tabIndex={0}
        aria-label={label}
        aria-describedby={tipId}
        className={
          children
            ? "inline-flex cursor-help items-center gap-1.5"
            : "inline-grid size-5 cursor-help place-items-center rounded-full text-muted"
        }
      >
        {children ?? <Info className="size-3.5" aria-hidden="true" />}
      </span>
      <span
        id={tipId}
        role="tooltip"
        className="pointer-events-none absolute bottom-full left-1/2 z-10 mb-1 hidden w-max max-w-64 -translate-x-1/2 rounded-sm border border-line-strong bg-panel px-2 py-1 text-label font-normal tracking-normal text-ink normal-case group-focus-within:block group-hover:block"
      >
        {text}
      </span>
    </span>
  );
}

/**
 * A titled block inside a results tab: an icon and a short serif word over a sigil rule; the
 * full title stays for screen readers. `<PanelBlock icon={Dices} short="Simulação" title="…">`
 */
export function PanelBlock({
  icon,
  short,
  title,
  children,
}: {
  icon: LucideIcon;
  short: string;
  title: string;
  children: ReactNode;
}) {
  return (
    <section className="grid gap-4">
      <h3 className="grid gap-1.5">
        <IconText
          icon={icon}
          label={title}
          short={short}
          className="font-display text-card leading-none font-semibold"
        />
        <SigilRule />
      </h3>
      {children}
    </section>
  );
}

/** A column's head: a serif title and, on the right, a count. */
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
      <h2 id={id} className="font-display text-card leading-none font-semibold">
        {title}
      </h2>
      <span className="flex items-center gap-3">
        {action}
        {aside && <span className="figure text-body text-muted">{aside}</span>}
      </span>
    </div>
  );
}
