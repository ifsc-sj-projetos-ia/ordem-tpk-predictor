import type { ReactNode } from "react";
import type { Catalog, Prediction, PresentationEncounter, Simulation } from "../api/types";
import { cn } from "../shared/cn";
import { formatCount, formatElapsed, formatInterval, formatPercent } from "../shared/format";
import { verdictFor } from "../shared/risk";
import { micro, verdictTextClass } from "../shared/ui";
import { ROLE_LIMITATIONS } from "./script";
import { isRevealed, type Phase, type Step } from "./steps";
import { Versus } from "./Versus";

export type SimulationSlot =
  { status: "running" } | { status: "done"; simulation: Simulation } | { status: "error" };

interface EncounterSlideProps {
  catalog: Catalog;
  step: Step;
  encounter: PresentationEncounter;
  prediction?: Prediction;
  simulation?: SimulationSlot;
}

const label = cn(micro, "text-pres-small");
const sub = "text-pres text-muted";

export function EncounterSlide({
  catalog,
  step,
  encounter,
  prediction,
  simulation,
}: EncounterSlideProps) {
  const shown = (phase: Phase) => isRevealed(step, phase);
  const lineup = !shown("book");
  return (
    <div className={cn("flex min-h-0 flex-col gap-4", lineup && "h-full justify-center")}>
      <h1
        id="pres-title"
        className={cn(
          "font-display leading-[1.02] font-black tracking-[-0.02em] uppercase",
          lineup ? "text-center text-[max(48px,7vh)]" : "text-[max(36px,4.6vh)]",
        )}
      >
        {encounter.title}
      </h1>
      <Versus catalog={catalog} encounter={encounter} compact={!lineup} />
      <div className={cn("grid gap-[var(--gutter)] lg:grid-cols-3", lineup && "hidden")}>
        <Reveal shown={shown("book")} className={card}>
          <p className={label}>O livro diz</p>
          <p className="flex min-h-[var(--text-pres-big)] items-center font-display text-[max(48px,min(7vh,3.6vw))] leading-none font-medium tracking-[-0.03em] max-lg:min-h-0 max-lg:text-[44px]">
            {prediction?.book?.label ?? "—"}
          </p>
          {prediction?.book && (
            <p className={cn(sub, "font-mono")}>
              VD {prediction.book.vd_sum} / NEX {prediction.book.nex_sum}
            </p>
          )}
        </Reveal>
        <Reveal shown={shown("model")} className={card}>
          <p className={label}>O modelo estima</p>
          <BigProbability value={prediction?.model?.p_tpk?.value} />
          <p className={sub}>na hora, sem simular</p>
        </Reveal>
        <Reveal shown={shown("simulator")} className={card}>
          <p className={label}>O simulador confirma</p>
          <SimulatorResult slot={simulation} />
        </Reveal>
      </div>
      <div className={cn("grid gap-[var(--gutter)] lg:grid-cols-3", lineup && "hidden")}>
        <Reveal shown={shown("why")} className="lg:col-span-2">
          <p className={label}>Por quê</p>
          <ul className="mt-2 grid gap-1 text-pres leading-[1.3]">
            {(prediction?.model?.factors ?? []).slice(0, 3).map((factor) => (
              <li key={factor.text}>
                <span
                  className={factor.direction === "up" ? "text-danger" : undefined}
                  aria-hidden="true"
                >
                  {factor.direction === "up" ? "↑" : "↓"}
                </span>{" "}
                {factor.text}
              </li>
            ))}
          </ul>
        </Reveal>
        <Reveal shown={shown("limitation")}>
          <p className={label}>Limite</p>
          <p className="mt-2 text-pres leading-[1.3] text-muted">
            {ROLE_LIMITATIONS[encounter.role]}
          </p>
        </Reveal>
      </div>
    </div>
  );
}

const card = "grid content-start gap-2 border border-accent/40 bg-black/40 px-6 py-4";

/** One part per step: hidden parts keep their room, so nothing jumps; opacity and a short rise. */
function Reveal({
  shown,
  className,
  children,
}: {
  shown: boolean;
  className?: string;
  children: ReactNode;
}) {
  return (
    <div
      className={cn(
        "transition-[opacity,transform] duration-360 ease-kit motion-reduce:transition-none",
        !shown && "invisible translate-y-2 opacity-0",
        className,
      )}
      aria-hidden={!shown}
    >
      {children}
    </div>
  );
}

function BigProbability({ value }: { value?: number }) {
  const verdict = value === undefined ? undefined : verdictFor(value);
  return (
    <p
      className={cn(
        "flex flex-wrap items-baseline gap-3 font-mono text-pres-big leading-none font-medium tracking-[-0.06em] max-lg:text-[64px]",
        verdictTextClass(verdict?.id),
      )}
    >
      {value === undefined ? "—" : formatPercent(value)}
      {verdict && (
        <span className="font-display text-pres leading-none tracking-[-0.01em]">
          {verdict.label}
        </span>
      )}
    </p>
  );
}

function SimulatorResult({ slot }: { slot?: SimulationSlot }) {
  if (!slot || slot.status === "running")
    return (
      <>
        <p className="font-mono text-pres-big leading-none text-muted max-lg:text-[64px]">…</p>
        <p className={sub}>Simulando {formatCount(1000)} combates</p>
      </>
    );
  if (slot.status === "error")
    return (
      <>
        <p className="font-mono text-pres-big leading-none max-lg:text-[64px]">—</p>
        <p className={sub}>A simulação falhou</p>
      </>
    );
  const { p_tpk: p, n, elapsed_ms: elapsed } = slot.simulation;
  return (
    <>
      <BigProbability value={p.value} />
      <p className={cn(sub, "font-mono")}>
        {p.low !== undefined && p.high !== undefined ? `${formatInterval(p.low, p.high)} · ` : ""}
        {formatElapsed(elapsed)}
      </p>
      <p className="sr-only">{formatCount(n)} combates simulados</p>
    </>
  );
}
