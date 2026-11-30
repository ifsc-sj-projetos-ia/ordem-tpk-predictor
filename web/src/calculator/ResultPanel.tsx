import * as Collapsible from "@radix-ui/react-collapsible";
import { ChevronDown } from "lucide-react";
import type { ReactNode } from "react";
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
import { micro, Panel, PanelHead, RiskBar, verdictTextClass } from "../shared/ui";
import { SIMULATION_COUNT, type PredictionState, type SimulationState } from "./usePrediction";

interface ResultPanelProps {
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

export function ResultPanel({ prediction, simulation, onSimulate }: ResultPanelProps) {
  const shown = prediction.prediction;
  const valid = shown?.valid === true;
  const tpk = valid ? shown.model?.p_tpk?.value : undefined;
  const death = valid ? shown.model?.p_any_death?.value : undefined;
  const verdict = tpk === undefined ? undefined : verdictFor(tpk);
  const running = simulation.status === "running";

  return (
    <Panel
      aria-labelledby="result-h"
      data-busy={prediction.busy || undefined}
      className="gap-3 *:shrink-0 sm:col-[7/span_6] sm:row-[2/span_2] sm:max-xl:sticky sm:max-xl:top-[calc(var(--nav)+16px)] sm:max-xl:self-start xl:col-[9/span_4] xl:row-[2/span_1]"
    >
      <PanelHead
        id="result-h"
        label="Risco de TPK"
        aside={<span className={cn(micro, "max-xl:hidden")}>Todos caídos ao mesmo tempo</span>}
      />
      <div
        className={cn(
          "mt-1 grid gap-2 transition-opacity duration-150",
          prediction.busy && "opacity-55",
        )}
        aria-live="polite"
      >
        <p
          className={cn(
            "result-pct font-mono text-[72px] leading-[0.92] font-medium tracking-[-0.06em] tabular-nums sm:text-[clamp(88px,7.6vw,128px)]",
            verdictTextClass(verdict?.id),
          )}
        >
          {tpk === undefined ? "—" : formatPercent(tpk)}
        </p>
        <p
          className={cn(
            "justify-self-start font-display text-[22px] leading-tight font-medium tracking-[-0.02em] sm:text-h3",
            verdict ? verdictTextClass(verdict.id) : "text-muted",
            verdict?.id === "deadly" && "rounded-sm bg-accent px-3 py-0.5 text-accent-ink",
          )}
        >
          {verdict?.label ?? emptyVerdict(prediction)}
        </p>
      </div>
      <RiskBar value={tpk ?? 0} verdict={verdict?.id} />
      <p className="min-h-[1.5em] text-small text-muted">
        {tpk === undefined ? " " : perHundred(tpk)}
      </p>

      <dl className="grid border-t border-hairline">
        <ResultRow term="Pelo menos uma morte">
          <span className="font-mono text-[22px]">
            {death === undefined ? "—" : formatPercent(death)}
          </span>
        </ResultRow>
        {valid && shown.book && (
          <ResultRow term="Livro">
            <span className="inline-block rounded-sm border border-line-strong px-2 py-1 font-mono text-small">
              {shown.book.label} · VD {shown.book.vd_sum} / NEX {shown.book.nex_sum}
            </span>
          </ResultRow>
        )}
      </dl>

      <ul className="grid gap-1">
        {noticesFor(shown, simulation).map((notice) => (
          <li
            key={notice.id}
            className="relative pl-4 text-small leading-snug before:absolute before:top-[0.55em] before:left-0 before:size-1.5 before:rotate-45 before:border before:border-danger"
          >
            {notice.text}
          </li>
        ))}
      </ul>

      <div className="mt-2 grid gap-3 xl:mt-auto">
        <button
          type="button"
          className="btn btn--primary h-auto min-h-[var(--btn-h)] w-full py-2 leading-tight whitespace-normal disabled:cursor-default disabled:opacity-50"
          onClick={onSimulate}
          disabled={!valid || running}
        >
          {running ? "Simulando…" : `Confirmar com ${formatCount(SIMULATION_COUNT)} simulações`}
        </button>
        <SimulationLine state={simulation} />
      </div>

      <Collapsible.Root className="border-t border-hairline pt-2 text-small">
        <Collapsible.Trigger className="group/limits flex min-h-11 w-full cursor-pointer items-center justify-between text-muted">
          O que não é simulado
          <ChevronDown
            className="size-4 transition-transform duration-150 group-data-[state=open]/limits:rotate-180"
            aria-hidden="true"
          />
        </Collapsible.Trigger>
        <Collapsible.Content>
          <ul className="grid gap-1 pb-2 text-ink">
            {NOT_SIMULATED.map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
        </Collapsible.Content>
      </Collapsible.Root>
    </Panel>
  );
}

function ResultRow({ term, children }: { term: string; children: ReactNode }) {
  return (
    <div className="flex min-h-11 items-center justify-between gap-4 border-b border-hairline">
      <dt className="text-muted">{term}</dt>
      <dd className="m-0 text-right">{children}</dd>
    </div>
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
      <p className="min-h-12 text-small text-danger">
        {state.message ?? "A simulação falhou. Tente de novo."}
      </p>
    );
  if (state.status !== "done")
    return <p className="min-h-12 text-small text-muted">Monte Carlo ao vivo no servidor</p>;
  const { p_tpk: p, n, elapsed_ms: elapsed } = state.simulation;
  const verdict = verdictFor(p.value);
  return (
    <div className="min-h-12" aria-live="polite">
      <p className={cn("flex items-baseline gap-3 text-[28px]", verdictTextClass(verdict.id))}>
        <span className="font-mono">{formatPercent(p.value)}</span>
        {p.low !== undefined && p.high !== undefined && (
          <span className="font-mono text-small text-muted">{formatInterval(p.low, p.high)}</span>
        )}
        <span className="ml-auto text-small font-medium">{verdict.label}</span>
      </p>
      <p className="text-small text-muted">
        {formatCount(n)} combates em {formatElapsed(elapsed)}
      </p>
    </div>
  );
}

/** One quiet line per notice: the server's own, plus what only the client knows. */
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
