import * as Collapsible from "@radix-ui/react-collapsible";
import { ChevronUp } from "lucide-react";
import type { ReactNode } from "react";
import { Link } from "react-router";
import type { Prediction } from "../api/types";
import { cn } from "../shared/cn";
import { formatCount, formatInterval, formatPercent } from "../shared/format";
import { verdictFor } from "../shared/risk";
import { micro, verdictTextClass } from "../shared/ui";
import { SIMULATION_COUNT, type PredictionState, type SimulationState } from "./usePrediction";

interface ResultBarProps {
  prediction: PredictionState;
  simulation: SimulationState;
  onSimulate: () => void;
}

const NOT_SIMULATED = [
  "Rituais e Sanidade",
  "Poderes de classe e trilhas",
  "Posicionamento, cobertura e flanco",
  "Reações: bloqueio, contra-ataque e esquiva",
  "Surpresa",
];

/** The payoff, always on screen: the model's TPK chance and the simulation's, side by side. */
export function ResultBar({ prediction, simulation, onSimulate }: ResultBarProps) {
  const shown = prediction.prediction;
  const valid = shown?.valid === true;
  const tpk = valid ? shown.model?.p_tpk?.value : undefined;
  const death = valid ? shown.model?.p_any_death?.value : undefined;
  const notice = noticeFor(shown, simulation);

  return (
    <section
      aria-labelledby="result-h"
      data-busy={prediction.busy || undefined}
      className="fixed inset-x-0 bottom-0 z-40 border-t border-accent/70 bg-bg/95 shadow-[0_-12px_40px_rgb(0_0_0/0.5)] backdrop-blur-sm"
    >
      <h2 id="result-h" className="sr-only">
        Risco de TPK
      </h2>
      <div className="wrap grid grid-cols-2 items-center gap-x-6 gap-y-2 py-3 lg:grid-cols-[auto_auto_minmax(0,1fr)_auto] lg:gap-x-12">
        <Figure
          label="Modelo"
          busy={prediction.busy}
          value={tpk}
          note={
            death === undefined ? emptyModel(prediction) : `alguma morte ${formatPercent(death)}`
          }
          numberClass="result-pct"
        />
        <SimulationFigure state={simulation} enabled={valid} onSimulate={onSimulate} />
        <div className="flex min-w-0 flex-wrap items-center gap-x-4 gap-y-1 text-small max-lg:col-span-full">
          {valid && shown.book && (
            <span className="border border-line-strong px-2 py-0.5 font-mono text-label text-muted">
              Livro: {shown.book.label}
            </span>
          )}
          {notice && <span className="text-muted">{notice}</span>}
          <Link
            to="/modelo"
            className="inline-flex min-h-11 items-center underline decoration-line-strong underline-offset-4 hover:decoration-ink"
          >
            Por que esse número?
          </Link>
        </div>
        <NotSimulated />
      </div>
    </section>
  );
}

/** One of the two big numbers: a micro label, the percentage and one short line under it. */
export function Figure({
  label,
  value,
  note,
  busy,
  numberClass,
  interval,
}: {
  label: string;
  value?: number;
  note: ReactNode;
  busy?: boolean;
  numberClass?: string;
  interval?: string;
}) {
  const verdict = value === undefined ? undefined : verdictFor(value);
  return (
    <div
      className={cn("grid gap-1 transition-opacity duration-150", busy && "opacity-55")}
      aria-live="polite"
    >
      <p className={micro}>{label}</p>
      <p className="flex items-baseline gap-2">
        <span
          className={cn(
            "font-mono text-[48px] leading-[0.9] font-semibold tracking-[-0.06em] tabular-nums lg:text-[72px]",
            numberClass,
            verdictTextClass(verdict?.id),
          )}
        >
          {value === undefined ? "—" : formatPercent(value)}
        </span>
        {interval && <span className="font-mono text-small text-muted">{interval}</span>}
      </p>
      <p className="text-small text-muted">{note}</p>
    </div>
  );
}

export function SimulationFigure({
  state,
  enabled,
  onSimulate,
  numberClass,
}: {
  state: SimulationState;
  enabled: boolean;
  onSimulate: () => void;
  numberClass?: string;
}) {
  if (state.status === "done") {
    const { p_tpk: p, n } = state.simulation;
    // An interval that rounds to one value ("0%") would only repeat the number beside it.
    const range =
      p.low !== undefined && p.high !== undefined ? formatInterval(p.low, p.high) : undefined;
    const interval = range?.includes("–") ? range : undefined;
    return (
      <Figure
        label="Simulação"
        value={p.value}
        interval={interval}
        note={`${formatCount(n)} combates`}
        numberClass={numberClass}
      />
    );
  }
  if (state.status === "running")
    return (
      <Figure
        label="Simulação"
        note={`simulando ${formatCount(SIMULATION_COUNT)}…`}
        numberClass={numberClass}
      />
    );
  return (
    <div className="grid justify-items-start gap-2">
      <p className={micro}>Simulação</p>
      <button
        type="button"
        className="btn btn--primary h-auto min-h-[var(--btn-h)] rounded-none py-2 leading-tight font-bold whitespace-normal disabled:cursor-default disabled:opacity-50"
        onClick={onSimulate}
        disabled={!enabled}
      >
        Simular {formatCount(SIMULATION_COUNT)} combates
      </button>
      {state.status === "error" && (
        <p className="text-small text-danger">{state.message ?? "Falhou. Tente de novo."}</p>
      )}
    </div>
  );
}

function NotSimulated() {
  return (
    <Collapsible.Root className="relative text-small max-lg:hidden">
      <Collapsible.Trigger
        className="group/limits inline-flex min-h-11 cursor-pointer items-center gap-1 px-2 text-muted hover:text-ink"
        title="O que não é simulado"
      >
        <span className="max-xl:sr-only">O que não é simulado</span>
        <ChevronUp
          className="size-4 transition-transform duration-150 group-data-[state=open]/limits:rotate-180"
          aria-hidden="true"
        />
      </Collapsible.Trigger>
      <Collapsible.Content className="absolute right-0 bottom-full mb-3 w-64 border border-line-strong bg-bg p-3">
        <p className={cn(micro, "mb-2")}>O que não é simulado</p>
        <ul className="grid gap-1 text-ink">
          {NOT_SIMULATED.map((item) => (
            <li key={item}>{item}</li>
          ))}
        </ul>
      </Collapsible.Content>
    </Collapsible.Root>
  );
}

function emptyModel({ prediction, failed }: PredictionState): string {
  if (failed) return "sem resposta do servidor";
  if (prediction && !prediction.valid)
    return prediction.problems.length === 1
      ? "corrija o campo marcado"
      : "corrija os campos marcados";
  if (prediction?.model && !prediction.model.available) return "modelo indisponível";
  return "calculando…";
}

/**
 * At most one short line, and only when it changes what to trust: the model missing or failing,
 * the fight outside what it was trained on, or the simulation landing far from it.
 */
export function noticeFor(
  prediction: Prediction | undefined,
  simulation: SimulationState,
): string | undefined {
  if (!prediction?.valid) return undefined;
  const ids = new Set((prediction.notices ?? []).map((notice) => notice.id));
  if (ids.has("model_unavailable") || prediction.model?.available === false)
    return "sem modelo: use a simulação";
  if (ids.has("model_failed")) return "o modelo falhou aqui: use a simulação";
  if (ids.has("outside_training") || prediction.in_training_range === false)
    return "fora do treino: confie na simulação";
  if (simulation.status === "done" && simulation.simulation.model_disagrees)
    return "modelo e simulação discordam: confie na simulação";
  return undefined;
}
