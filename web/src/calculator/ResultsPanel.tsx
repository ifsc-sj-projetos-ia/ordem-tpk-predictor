import * as Tabs from "@radix-ui/react-tabs";
import {
  BookOpen,
  Brain,
  Dices,
  Skull,
  Swords,
  TriangleAlert,
  WandSparkles,
  type LucideIcon,
} from "lucide-react";
import type { ReactNode } from "react";
import type { Catalog, Encounter, Prediction, TpkApi } from "../api/types";
import { EncounterStats } from "../model/EncounterStats";
import { ModelReportView } from "../model/ModelReport";
import { cn } from "../shared/cn";
import { formatCount, formatInterval, formatPercent } from "../shared/format";
import { ChalkRing } from "../shared/Mark";
import { verdictFor } from "../shared/risk";
import { Hint, IconText, verdictTextClass } from "../shared/ui";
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
      <div className="fibre grid grid-cols-2 border border-accent/40">
        <ModelFigure prediction={prediction} />
        <SimulationFigure state={simulation} enabled={valid} onSimulate={props.onSimulate} />
      </div>
      <ResultMeta prediction={prediction.prediction} />
      <ResultTabs {...props} />
    </section>
  );
}

const tabTrigger = cn(
  "relative inline-flex h-11 cursor-pointer items-center gap-2 px-4 font-display text-card font-semibold text-muted transition-colors duration-150 hover:text-ink",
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
          <Swords className="size-4" strokeWidth={1.6} aria-hidden="true" />
          Combate
        </Tabs.Trigger>
        <Tabs.Trigger value="model" className={tabTrigger}>
          <Brain className="size-4" strokeWidth={1.6} aria-hidden="true" />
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

// The number sits inside a chalk circle of one size in every state (a dash, the number, the
// button), so nothing under it moves when the answer arrives.
const ring =
  "relative grid size-[clamp(104px,8vw,148px)] place-items-center text-danger/70 [@media(max-height:800px)]:size-[clamp(96px,7vw,120px)]";
const bigNumber =
  "figure text-[clamp(36px,3.2vw,56px)] leading-none tracking-[-0.01em] transition-opacity duration-150";

/** One of the two numbers: its icon and word, the number in its circle, one line under it. */
function Figure({
  icon: Icon,
  label,
  row,
  note,
}: {
  icon: LucideIcon;
  label: string;
  row: ReactNode;
  note: ReactNode;
}) {
  return (
    <div className="grid min-w-0 content-start justify-items-center gap-2 px-3 py-3 first:border-r first:border-accent/30 lg:py-4">
      <p className="flex items-center gap-1.5 font-display text-card leading-none font-semibold">
        <Icon className="size-4 text-danger" strokeWidth={1.6} aria-hidden="true" />
        {label}
      </p>
      <div className={ring}>
        <ChalkRing />
        {row}
      </div>
      <p className="flex min-h-6 items-center text-center text-small text-muted" aria-live="polite">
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
        busy && "animate-pulse",
      )}
    >
      {value === undefined ? "—" : formatPercent(value)}
    </span>
  );
}

/** A number led by its icon; the words stay for a screen reader. */
function Counted({ icon, label, shown }: { icon: LucideIcon; label: string; shown: string }) {
  return <IconText icon={icon} label={label} short={shown} className="figure text-body text-ink" />;
}

export function ModelFigure({ prediction }: { prediction: PredictionState }) {
  const shown = prediction.prediction;
  const model = shown?.valid ? shown.model : undefined;
  const tpk = model?.p_tpk?.value;
  const death = model?.p_any_death?.value;
  return (
    <Figure
      icon={Brain}
      label="Modelo"
      row={<Percent value={tpk} busy={prediction.busy} />}
      note={
        death === undefined ? (
          emptyModel(prediction)
        ) : (
          <Counted
            icon={Skull}
            label={`alguma morte ${formatPercent(death)}`}
            shown={formatPercent(death)}
          />
        )
      }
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
        icon={Dices}
        label="Simulação"
        row={<Percent value={p.value} />}
        note={
          <span className="inline-flex items-center gap-3">
            {interval && <span className="figure text-body text-ink">{interval}</span>}
            <Counted icon={Dices} label={`${formatCount(n)} combates`} shown={formatCount(n)} />
          </span>
        }
      />
    );
  }
  if (state.status === "running")
    return (
      <Figure
        icon={Dices}
        label="Simulação"
        row={<span className={cn(bigNumber, "animate-pulse text-line-strong")}>…</span>}
        note={`simulando ${formatCount(SIMULATION_COUNT)}…`}
      />
    );
  return (
    <Figure
      icon={Dices}
      label="Simulação"
      row={
        <button
          type="button"
          className="grid size-[74%] cursor-pointer place-content-center justify-items-center gap-1 rounded-full bg-accent font-display text-body font-semibold text-white transition-[filter,transform] duration-150 hover:enabled:brightness-125 active:enabled:scale-[.97] disabled:cursor-default disabled:opacity-40"
          onClick={onSimulate}
          disabled={!enabled}
          aria-label={`Simular ${formatCount(SIMULATION_COUNT)} combates`}
          title={`Simular ${formatCount(SIMULATION_COUNT)} combates`}
        >
          <Dices className="size-7" strokeWidth={1.4} aria-hidden="true" />
          Simular
        </button>
      }
      note={
        state.status === "error" && (
          <span className="text-danger">{state.message ?? "Falhou. Tente de novo."}</span>
        )
      }
    />
  );
}

/**
 * The rulebook's verdict, the line when the model is missing, and the mark for threats whose
 * abilities the simulator only approximates (it covers both numbers, so it sits under both).
 */
function ResultMeta({ prediction }: { prediction?: Prediction }) {
  const book = prediction?.valid ? prediction.book : undefined;
  const notice = noticeFor(prediction);
  const approximated = approximationFor(prediction);
  return (
    <p className="flex min-h-7 flex-wrap items-center gap-x-4 gap-y-1 text-small">
      {book && (
        <IconText
          icon={BookOpen}
          label={`Livro: ${book.label}`}
          short={book.label}
          className="font-display text-card leading-none font-semibold whitespace-nowrap"
        />
      )}
      {notice && (
        <span className="inline-flex items-center gap-1.5 text-danger">
          <TriangleAlert className="size-4 flex-none" aria-hidden="true" />
          {notice}
        </span>
      )}
      {approximated && (
        <Hint label={`Habilidades aproximadas. ${approximated}`} text={approximated}>
          <span aria-hidden="true" className="inline-flex items-center gap-1.5 text-muted">
            <WandSparkles className="size-4 flex-none" strokeWidth={1.6} />
            habilidades aproximadas
          </span>
        </Hint>
      )}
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

/** One short line, only when there is no model answer to read. */
export function noticeFor(prediction: Prediction | undefined): string | undefined {
  if (!prediction?.valid) return undefined;
  const ids = new Set((prediction.notices ?? []).map((notice) => notice.id));
  if (ids.has("model_unavailable") || prediction.model?.available === false)
    return "sem modelo: use a simulação";
  if (ids.has("model_failed")) return "o modelo falhou aqui: use a simulação";
  return undefined;
}

/** The server's line naming the approximated threats, for the tooltip; undefined when none. */
export function approximationFor(prediction: Prediction | undefined): string | undefined {
  if (!prediction?.valid) return undefined;
  return prediction.notices?.find((notice) => notice.id === "simulator_approximates")?.text;
}
