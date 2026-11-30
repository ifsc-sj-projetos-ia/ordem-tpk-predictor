import * as Tabs from "@radix-ui/react-tabs";
import type { ReactNode } from "react";
import type { Catalog, Encounter, Prediction, TpkApi } from "../api/types";
import { EncounterStats } from "../model/EncounterStats";
import { ModelReportView } from "../model/ModelReport";
import { cn } from "../shared/cn";
import { formatCount, formatInterval, formatPercent } from "../shared/format";
import { verdictFor } from "../shared/risk";
import { micro, verdictTextClass } from "../shared/ui";
import { SIMULATION_COUNT, type PredictionState, type SimulationState } from "./usePrediction";

interface ResultsPanelProps {
  api: TpkApi;
  catalog: Catalog;
  encounter: Encounter;
  prediction: PredictionState;
  simulation: SimulationState;
  onSimulate: () => void;
}

/** The right column: the two numbers on top, then why (this fight) and the model (overall). */
export function ResultsPanel(props: ResultsPanelProps) {
  const { prediction, simulation } = props;
  const valid = prediction.prediction?.valid === true;
  return (
    <section
      aria-labelledby="result-h"
      className="flex min-h-0 min-w-0 flex-col gap-3"
      data-busy={prediction.busy || undefined}
    >
      <h2 id="result-h" className="sr-only">
        Risco de TPK
      </h2>
      <div className="grid grid-cols-2 border border-line bg-panel/70">
        <ModelFigure prediction={prediction} />
        <SimulationFigure state={simulation} enabled={valid} onSimulate={props.onSimulate} />
      </div>
      <ResultMeta prediction={prediction.prediction} simulation={simulation} />
      <ResultTabs {...props} />
    </section>
  );
}

const tabTrigger = cn(
  "relative inline-flex h-10 cursor-pointer items-center px-4 text-label font-bold tracking-[0.14em] text-muted uppercase transition-colors duration-150 hover:text-ink",
  "after:absolute after:inset-x-4 after:-bottom-px after:h-0.5 after:bg-transparent after:transition-colors",
  "data-[state=active]:text-ink data-[state=active]:after:bg-danger",
);
const tabPanel =
  "min-h-0 flex-1 pt-5 pb-6 [scrollbar-color:var(--line-strong)_transparent] [scrollbar-width:thin] focus-visible:outline-offset-[-2px] lg:overflow-y-auto lg:pr-3 lg:[mask-image:linear-gradient(to_bottom,transparent,#000_16px,#000_calc(100%-24px),transparent)]";

function ResultTabs({ api, catalog, encounter, prediction, simulation }: ResultsPanelProps) {
  return (
    <Tabs.Root defaultValue="why" className="flex min-h-0 flex-1 flex-col">
      <Tabs.List aria-label="Detalhes do resultado" className="flex border-b border-line">
        <Tabs.Trigger value="why" className={tabTrigger}>
          Por quê
        </Tabs.Trigger>
        <Tabs.Trigger value="model" className={tabTrigger}>
          Modelo
        </Tabs.Trigger>
      </Tabs.List>
      <Tabs.Content value="why" className={tabPanel}>
        <EncounterStats
          api={api}
          catalog={catalog}
          encounter={encounter}
          prediction={prediction.prediction}
          simulation={simulation}
        />
      </Tabs.Content>
      <Tabs.Content value="model" className={tabPanel}>
        <ModelReportView api={api} />
      </Tabs.Content>
    </Tabs.Root>
  );
}

// The number row keeps one height in every state (a dash, the number, the button), so nothing
// under it moves when the answer arrives.
const numberRow = "flex h-[clamp(56px,4.6vw,80px)] items-center gap-3";
const bigNumber =
  "font-mono text-[clamp(44px,4.1vw,72px)] leading-none font-semibold tracking-[-0.06em] tabular-nums transition-opacity duration-150";

/** One of the two numbers: a micro label, a fixed-height number row and one line under it. */
function Figure({ label, row, note }: { label: string; row: ReactNode; note: ReactNode }) {
  return (
    <div className="grid min-w-0 content-start gap-2 p-4 first:border-r first:border-line lg:p-5">
      <p className={micro}>{label}</p>
      <div className={numberRow}>{row}</div>
      <p className="min-h-5 text-small text-muted" aria-live="polite">
        {note}
      </p>
    </div>
  );
}

function Percent({ value, busy }: { value?: number; busy?: boolean }) {
  const verdict = value === undefined ? undefined : verdictFor(value);
  return (
    <span
      className={cn(
        bigNumber,
        "result-pct",
        value === undefined ? "text-line-strong" : verdictTextClass(verdict?.id),
        busy && "opacity-50",
      )}
    >
      {value === undefined ? "—" : formatPercent(value)}
    </span>
  );
}

export function ModelFigure({ prediction }: { prediction: PredictionState }) {
  const shown = prediction.prediction;
  const model = shown?.valid ? shown.model : undefined;
  const tpk = model?.p_tpk?.value;
  const death = model?.p_any_death?.value;
  return (
    <Figure
      label="Modelo"
      row={<Percent value={tpk} busy={prediction.busy} />}
      note={death === undefined ? emptyModel(prediction) : `alguma morte ${formatPercent(death)}`}
    />
  );
}

export function SimulationFigure({
  state,
  enabled,
  onSimulate,
}: {
  state: SimulationState;
  enabled: boolean;
  onSimulate: () => void;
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
        row={<Percent value={p.value} />}
        note={
          <>
            {interval && <span className="font-mono text-ink tabular-nums">{interval}</span>}
            {interval && " em "}
            <span>{formatCount(n)} combates</span>
          </>
        }
      />
    );
  }
  if (state.status === "running")
    return (
      <Figure
        label="Simulação"
        row={<span className={cn(bigNumber, "animate-pulse text-line-strong")}>…</span>}
        note={`simulando ${formatCount(SIMULATION_COUNT)}…`}
      />
    );
  return (
    <Figure
      label="Simulação"
      row={
        <button
          type="button"
          className="btn btn--primary h-auto min-h-11 rounded-none px-4 py-2 text-small leading-tight font-bold whitespace-normal disabled:cursor-default disabled:opacity-50"
          onClick={onSimulate}
          disabled={!enabled}
        >
          Simular {formatCount(SIMULATION_COUNT)} combates
        </button>
      }
      note={
        state.status === "error" ? (
          <span className="text-danger">{state.message ?? "Falhou. Tente de novo."}</span>
        ) : (
          "confere o modelo"
        )
      }
    />
  );
}

/** The rulebook's verdict and, when there is one, the line that changes what to trust. */
function ResultMeta({
  prediction,
  simulation,
}: {
  prediction?: Prediction;
  simulation: SimulationState;
}) {
  const book = prediction?.valid ? prediction.book : undefined;
  const notice = noticeFor(prediction, simulation);
  return (
    <p className="flex min-h-7 flex-wrap items-center gap-x-3 gap-y-1 text-small">
      {book && (
        <span className="border border-line-strong px-2 py-0.5 font-mono text-label whitespace-nowrap text-ink">
          Livro: {book.label}
        </span>
      )}
      {notice && <span className="text-danger">{notice}</span>}
    </p>
  );
}

function emptyModel({ prediction, failed }: PredictionState): string {
  if (failed) return "sem resposta do servidor";
  if (prediction && !prediction.valid) {
    if (prediction.problems.every((problem) => problem.field === "threats"))
      return "escolha uma ameaça";
    return prediction.problems.length === 1
      ? "corrija o campo marcado"
      : "corrija os campos marcados";
  }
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
