import type { ReactNode } from "react";
import type { Catalog, Prediction, PresentationEncounter, Simulation } from "../api/types";
import { contributionRows } from "../model/chartData";
import { ContributionChart } from "../model/charts";
import { cn } from "../shared/cn";
import { formatCount, formatInterval, formatPercent } from "../shared/format";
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
const CONTRIBUTION_ROWS = 5;

export function EncounterSlide({
  catalog,
  step,
  encounter,
  prediction,
  simulation,
}: EncounterSlideProps) {
  const shown = (phase: Phase) => isRevealed(step, phase);
  const lineup = !shown("book");
  const contributions = prediction?.model?.contributions;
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
      <div
        className={cn(
          "grid gap-[var(--gutter)] lg:grid-cols-[minmax(0,0.7fr)_minmax(0,1fr)_minmax(0,1fr)]",
          lineup && "hidden",
        )}
      >
        <Reveal shown={shown("book")} className={card}>
          <p className={label}>Livro</p>
          <p className="font-display text-[max(36px,min(5vh,2.6vw))] leading-none font-medium tracking-[-0.03em]">
            {prediction?.book?.label ?? "—"}
          </p>
          {prediction?.book && (
            <p className={cn(sub, "font-mono")}>
              VD {prediction.book.vd_sum} / NEX {prediction.book.nex_sum}
            </p>
          )}
        </Reveal>
        <Reveal shown={shown("model")} className={card}>
          <p className={label}>Modelo</p>
          <BigProbability value={prediction?.model?.p_tpk?.value} />
          <p className={sub}>na hora</p>
        </Reveal>
        <Reveal shown={shown("simulator")} className={card}>
          <p className={label}>Simulação</p>
          <SimulatorResult slot={simulation} />
        </Reveal>
      </div>
      <div className={cn("grid gap-[var(--gutter)] lg:grid-cols-3", lineup && "hidden")}>
        <Reveal shown={shown("chart")} className="lg:col-span-2">
          {contributions?.length ? (
            <ContributionChart
              rows={contributionRows(contributions, CONTRIBUTION_ROWS)}
              scale="projector"
            />
          ) : (
            <p className={sub}>O servidor ainda não explica o modelo.</p>
          )}
        </Reveal>
        <div className="grid content-start gap-6">
          <Reveal shown={shown("why")}>
            <p className={label}>Por quê</p>
            <ul className="mt-2 grid gap-1 text-pres leading-[1.3]">
              {(prediction?.model?.factors ?? []).slice(0, 2).map((factor) => (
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
    </div>
  );
}

const card = "grid content-start gap-2 border border-accent/40 bg-panel/70 px-6 py-4";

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
        "font-mono text-pres-big leading-none font-medium tracking-[-0.06em] max-lg:text-[64px]",
        verdictTextClass(verdict?.id),
      )}
    >
      {value === undefined ? "—" : formatPercent(value)}
    </p>
  );
}

function SimulatorResult({ slot }: { slot?: SimulationSlot }) {
  if (!slot || slot.status === "running")
    return (
      <>
        <p className="font-mono text-pres-big leading-none text-muted max-lg:text-[64px]">…</p>
        <p className={sub}>simulando {formatCount(1000)}</p>
      </>
    );
  if (slot.status === "error")
    return (
      <>
        <p className="font-mono text-pres-big leading-none max-lg:text-[64px]">—</p>
        <p className={sub}>falhou</p>
      </>
    );
  const { p_tpk: p, n } = slot.simulation;
  return (
    <>
      <BigProbability value={p.value} />
      <p className={cn(sub, "font-mono")}>
        {p.low !== undefined && p.high !== undefined ? `${formatInterval(p.low, p.high)} · ` : ""}
        {formatCount(n)} combates
      </p>
    </>
  );
}
