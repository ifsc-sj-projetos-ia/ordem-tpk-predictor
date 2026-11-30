import * as Collapsible from "@radix-ui/react-collapsible";
import { ChevronUp } from "lucide-react";
import type { Notice, Prediction, Simulation } from "../api/types";
import { cn } from "../shared/cn";
import {
  formatCount,
  formatElapsed,
  formatInterval,
  formatPercent,
  perHundred,
} from "../shared/format";
import { verdictFor } from "../shared/risk";
import { micro, RiskBar, verdictTextClass } from "../shared/ui";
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

/** The payoff, always on screen: the TPK chance huge, its verdict, and the live confirmation. */
export function ResultBar({ prediction, simulation, onSimulate }: ResultBarProps) {
  const shown = prediction.prediction;
  const valid = shown?.valid === true;
  const tpk = valid ? shown.model?.p_tpk?.value : undefined;
  const death = valid ? shown.model?.p_any_death?.value : undefined;
  const verdict = tpk === undefined ? undefined : verdictFor(tpk);
  const running = simulation.status === "running";
  const notices = noticesFor(shown, simulation);

  return (
    <section
      aria-labelledby="result-h"
      data-busy={prediction.busy || undefined}
      className="fixed inset-x-0 bottom-0 z-40 border-t border-accent/70 bg-bg/95 shadow-[0_-12px_40px_rgb(0_0_0/0.5)] backdrop-blur-sm"
    >
      <RiskBar value={tpk ?? 0} verdict={verdict?.id} />
      <div className="wrap grid grid-cols-[auto_minmax(0,1fr)] items-center gap-x-5 gap-y-2 py-3 lg:grid-cols-[auto_auto_auto_minmax(0,1fr)_auto] lg:gap-x-8">
        <div
          className={cn(
            "flex items-baseline gap-4 transition-opacity duration-150",
            prediction.busy && "opacity-55",
          )}
          aria-live="polite"
        >
          <p
            className={cn(
              "result-pct font-mono text-[56px] leading-[0.9] font-semibold tracking-[-0.06em] tabular-nums lg:text-[84px]",
              verdictTextClass(verdict?.id),
            )}
          >
            {tpk === undefined ? "—" : formatPercent(tpk)}
          </p>
        </div>
        <div className="grid gap-1">
          <p id="result-h" className={micro}>
            Risco de TPK
          </p>
          <p
            className={cn(
              "font-display text-[26px] leading-none font-black tracking-[-0.01em] uppercase lg:text-[36px]",
              verdict
                ? verdictTextClass(verdict.id)
                : "text-[18px] text-muted normal-case lg:text-[20px]",
            )}
          >
            {verdict?.label ?? emptyVerdict(prediction)}
          </p>
          <p className="text-small text-muted">{tpk === undefined ? " " : perHundred(tpk)}</p>
        </div>
        <dl className="grid gap-1 max-lg:col-span-full max-lg:flex max-lg:flex-wrap max-lg:gap-x-4 max-sm:hidden">
          <div className="flex items-baseline gap-2">
            <dt className={micro}>Alguma morte</dt>
            <dd className="m-0 font-mono text-[22px]">
              {death === undefined ? "—" : formatPercent(death)}
            </dd>
          </div>
          {valid && shown.book && (
            <div>
              <dt className="sr-only">Livro</dt>
              <dd className="m-0 inline-block border border-line-strong px-2 py-0.5 font-mono text-label">
                Livro: {shown.book.label} · VD {shown.book.vd_sum} / NEX {shown.book.nex_sum}
              </dd>
            </div>
          )}
        </dl>
        <div className="min-w-0 max-lg:col-span-full">
          <SimulationLine state={simulation} />
          {notices.length > 0 && (
            <p
              className="truncate text-small text-muted"
              title={notices.map((n) => n.text).join(" ")}
            >
              {notices.map((notice) => notice.text).join(" · ")}
            </p>
          )}
        </div>
        <div className="flex items-center gap-2 max-lg:col-span-full">
          <button
            type="button"
            className="btn btn--primary h-auto min-h-[var(--btn-h)] flex-1 rounded-none py-2 leading-tight font-bold whitespace-normal disabled:cursor-default disabled:opacity-50"
            onClick={onSimulate}
            disabled={!valid || running}
          >
            {running ? "Simulando…" : `Confirmar com ${formatCount(SIMULATION_COUNT)} simulações`}
          </button>
          <NotSimulated />
        </div>
      </div>
    </section>
  );
}

function NotSimulated() {
  return (
    <Collapsible.Root className="relative text-small">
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

function emptyVerdict({ prediction, failed }: PredictionState): string {
  if (failed) return "Sem resposta do servidor";
  if (prediction && !prediction.valid)
    return prediction.problems.length === 1
      ? "Corrija o campo marcado"
      : "Corrija os campos marcados";
  if (prediction?.model && !prediction.model.available) return "Modelo indisponível";
  return "Calculando…";
}

function SimulationLine({ state }: { state: SimulationState }) {
  if (state.status === "error")
    return (
      <p className="text-small text-danger">
        {state.message ?? "A simulação falhou. Tente de novo."}
      </p>
    );
  if (state.status !== "done") return null;
  const { p_tpk: p, n, elapsed_ms: elapsed } = state.simulation;
  const verdict = verdictFor(p.value);
  return (
    <p className="flex flex-wrap items-baseline gap-x-3" aria-live="polite">
      <span className={cn("font-mono text-[24px] font-semibold", verdictTextClass(verdict.id))}>
        {formatPercent(p.value)}
      </span>
      {p.low !== undefined && p.high !== undefined && (
        <span className="font-mono text-small text-muted">{formatInterval(p.low, p.high)}</span>
      )}
      <span className="text-small text-muted">
        {formatCount(n)} combates em {formatElapsed(elapsed)}
      </span>
    </p>
  );
}

/** One quiet line of notices: the server's own, plus what only the client knows. */
export function noticesFor(
  prediction: Prediction | undefined,
  simulation: SimulationState,
): Notice[] {
  const notices: Notice[] = [...(prediction?.notices ?? [])];
  const has = (id: string) => notices.some((notice) => notice.id === id);
  if (
    prediction?.valid &&
    prediction.model &&
    !prediction.model.available &&
    !has("model_unavailable")
  )
    notices.push({
      id: "model_unavailable",
      text: "Modelo indisponível: use a simulação para medir o risco.",
    });
  if (prediction?.valid && prediction.in_training_range === false && !has("outside_training"))
    notices.push({
      id: "outside_training",
      text: "Fora da faixa de treino: confirme com a simulação.",
    });
  if (simulation.status === "done" && simulation.simulation.model_disagrees)
    notices.push({ id: "model_disagrees", text: modelDisagreement(simulation.simulation) });
  return notices;
}

function modelDisagreement(simulation: Simulation): string {
  return `A simulação deu ${formatPercent(simulation.p_tpk.value)}, longe do modelo: confie na simulação.`;
}
