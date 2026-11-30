import type { CSSProperties, ReactNode } from "react";
import { cn } from "../shared/cn";
import { formatPercent } from "../shared/format";
import { logistic } from "../shared/logOdds";
import type { WaterfallStep } from "./chartData";

// The track is drawn in log-odds, the space the model adds up in, so a step from 1% to 3% shows
// as clearly as one from 40% to 60%; the ticks and every number are percentages.
const SPAN = 5.5; // ±5,5 log-odds: 0,4% to 99,6%
const TICKS = [0.01, 0.1, 0.5, 0.9, 0.99];
const STEP_DELAY_MS = 90;

const place = (logOdds: number) =>
  ((Math.min(SPAN, Math.max(-SPAN, logOdds)) + SPAN) / (2 * SPAN)) * 100;
const tickAt = (p: number) => place(Math.log(p / (1 - p)));

const decimal = new Intl.NumberFormat("pt-BR", { maximumFractionDigits: 1 });
const points = (delta: number) => {
  const pp = Math.abs(delta) * 100;
  if (pp < 0.05) return "0 p.p.";
  const text = pp < 1 ? pp.toFixed(1).replace(".", ",") : String(Math.round(pp));
  return `${delta >= 0 ? "+" : "−"}${text} p.p.`;
};

// Label, track, then the step and the running chance in two fixed columns, so numbers line up.
const row =
  "grid grid-cols-[minmax(0,6.5rem)_minmax(0,1fr)_4.5rem_2.5rem] items-center gap-x-2 sm:grid-cols-[minmax(0,10.5rem)_minmax(0,1fr)_4.5rem_2.5rem]";
const figure = "text-right font-mono whitespace-nowrap tabular-nums";

/**
 * The model's number built step by step: each row moves the chance from where the last one left
 * it. The rows replay, one after another, whenever the steps change (not under reduced motion).
 */
export function Waterfall({ steps, final }: { steps: WaterfallStep[]; final: number }) {
  const signature = steps.map((s) => s.to.toFixed(3)).join();
  return (
    <figure className="grid gap-1" aria-label="Como o modelo chegou nesse número">
      <ol key={signature} className="grid gap-1">
        {steps.map((step, index) => (
          <StepRow key={step.label} step={step} index={index} />
        ))}
        <li
          className={cn(
            row,
            "mt-1 animate-row-in border-t border-line pt-2 motion-reduce:animate-none",
          )}
          style={delay(steps.length)}
        >
          <span className="text-small font-bold">Modelo</span>
          <Track>
            <Dot at={place(Math.log(final / (1 - final)))} className="bg-danger" />
          </Track>
          <span />
          <span className={cn(figure, "text-small font-semibold")}>{formatPercent(final)}</span>
        </li>
      </ol>
      <div className={row} aria-hidden="true">
        <span />
        <span className="relative h-4 font-mono text-[11px] text-muted">
          {TICKS.map((p) => (
            <span key={p} className="absolute -translate-x-1/2" style={{ left: `${tickAt(p)}%` }}>
              {formatPercent(p)}
            </span>
          ))}
        </span>
        <span />
        <span />
      </div>
    </figure>
  );
}

const delay = (index: number): CSSProperties => ({ animationDelay: `${index * STEP_DELAY_MS}ms` });

function StepRow({ step, index }: { step: WaterfallStep; index: number }) {
  const pFrom = logistic(step.from);
  const pTo = logistic(step.to);
  const up = step.to >= step.from;
  const [left, right] = [place(Math.min(step.from, step.to)), place(Math.max(step.from, step.to))];
  return (
    <li
      className={cn(row, "min-h-7 animate-row-in text-small motion-reduce:animate-none")}
      style={delay(index)}
    >
      <span className="flex min-w-0 flex-wrap items-baseline gap-x-1.5">
        <span className={cn(step.kind === "base" && "text-muted")}>{step.label}</span>
        {step.value !== undefined && (
          <span className="font-mono text-label text-muted tabular-nums">
            {decimal.format(step.value)}
          </span>
        )}
      </span>
      <Track>
        {step.kind === "base" ? (
          <Dot at={place(step.from)} className="bg-muted" />
        ) : (
          <span
            className={cn(
              "absolute top-1/2 h-3 min-w-0.5 -translate-y-1/2 rounded-[2px] animate-bar-grow motion-reduce:animate-none",
              step.kind === "calibration"
                ? "bg-muted"
                : up
                  ? "bg-[var(--chart-model)]"
                  : "bg-[var(--chart-book)]",
            )}
            style={{
              left: `${left}%`,
              width: `${right - left}%`,
              transformOrigin: up ? "left" : "right",
              ...delay(index),
            }}
          />
        )}
      </Track>
      <span className={cn(figure, "text-label text-muted")}>
        {step.kind !== "base" && points(pTo - pFrom)}
      </span>
      <span className={figure}>{formatPercent(pTo)}</span>
    </li>
  );
}

function Track({ children }: { children: ReactNode }) {
  return (
    <span className="relative block h-5" aria-hidden="true">
      {TICKS.map((p) => (
        <span
          key={p}
          className={cn("absolute inset-y-0 w-px", p === 0.5 ? "bg-line-strong" : "bg-line")}
          style={{ left: `${tickAt(p)}%` }}
        />
      ))}
      {children}
    </span>
  );
}

function Dot({ at, className }: { at: number; className: string }) {
  return (
    <span
      className={cn(
        "absolute top-1/2 size-2.5 -translate-x-1/2 -translate-y-1/2 rounded-full",
        className,
      )}
      style={{ left: `${at}%` }}
    />
  );
}
