import * as ToggleGroup from "@radix-ui/react-toggle-group";
import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router";
import type { Catalog, Encounter, SweepVary, TpkApi } from "../api/types";
import { useRememberedEncounter } from "../calculator/currentEncounter";
import { Figure, SimulationFigure } from "../calculator/ResultBar";
import { usePrediction, useSimulation, type SimulationState } from "../calculator/usePrediction";
import { formatPercent } from "../shared/format";
import { micro } from "../shared/ui";
import { contributionRows, currentPoint, partyNex, sweptThreat } from "./chartData";
import {
  ComparisonChart,
  ContributionChart,
  downedRows,
  HistogramChart,
  roundsRows,
  SweepChart,
} from "./charts";

const SWEEP_MAX = 8;
// Below the page's h1: here the two numbers are data under the title, not the headline.
const FIGURE_SIZE = "text-[40px] lg:text-[56px]";

/** The calculator's encounter, explained: what weighed, what-if curves and the simulation's spread. */
export function EncounterStats({ api, catalog }: { api: TpkApi; catalog: Catalog }) {
  const { encounter } = useRememberedEncounter(api, catalog);
  if (!encounter)
    return (
      <p className="text-muted" role="status">
        Carregando o combate…
      </p>
    );
  return <EncounterCharts api={api} catalog={catalog} encounter={encounter} />;
}

function EncounterCharts({
  api,
  catalog,
  encounter,
}: {
  api: TpkApi;
  catalog: Catalog;
  encounter: Encounter;
}) {
  const prediction = usePrediction(api, encounter);
  const simulation = useSimulation(api, encounter);
  const answer = prediction.prediction?.valid ? prediction.prediction : undefined;
  const tpk = answer?.model?.p_tpk?.value;
  const death = answer?.model?.p_any_death?.value;
  const contributions = answer?.model?.contributions;
  const [picked, setPicked] = useState<string>();
  const threatId = encounter.threats.some((t) => t.id === picked) ? picked : sweptThreat(encounter);
  const label = (id?: string) => catalog.threats.find((t) => t.id === id)?.label ?? id ?? "";

  return (
    <div className="grid gap-8">
      <div className="grid items-end gap-x-[var(--gutter)] gap-y-6 sm:grid-cols-2 lg:grid-cols-3">
        <Figure
          label="Modelo"
          value={tpk}
          busy={prediction.busy}
          note={death === undefined ? "calculando…" : `alguma morte ${formatPercent(death)}`}
          numberClass={FIGURE_SIZE}
        />
        <SimulationFigure
          state={simulation.state}
          enabled={answer !== undefined}
          onSimulate={simulation.run}
          numberClass={FIGURE_SIZE}
        />
        <p className="text-small sm:col-span-2 lg:col-span-1">
          {summary(encounter, label)} ·{" "}
          <Link to="/" className="underline underline-offset-4">
            mudar o combate
          </Link>
        </p>
      </div>
      <div className="grid gap-x-[var(--gutter)] gap-y-8 lg:grid-cols-3">
        {contributions?.length ? (
          <ContributionChart rows={contributionRows(contributions)} />
        ) : (
          <Empty
            title="Peso de cada fator neste combate"
            text="O servidor ainda não explica o modelo."
          />
        )}
        {threatId && (
          <div className="grid content-start gap-3">
            <ThreatChoice
              threats={encounter.threats.map((t) => t.id)}
              value={threatId}
              label={label}
              onPick={setPicked}
            />
            <Sweep
              api={api}
              encounter={encounter}
              vary={{ kind: "threat_count", id: threatId, max: SWEEP_MAX }}
              current={encounter.threats.find((t) => t.id === threatId)?.count}
              title={`Risco com mais ${label(threatId)}`}
              xName={(x) => `${x}× ${label(threatId)}`}
            />
          </div>
        )}
        <Sweep
          api={api}
          encounter={encounter}
          vary={{ kind: "nex" }}
          current={partyNex(encounter)}
          title="Risco por NEX do grupo"
          xName={(x) => `NEX ${x}`}
        />
      </div>
      <SimulationCharts state={simulation.state} model={{ tpk, death }} />
    </div>
  );
}

function summary(encounter: Encounter, label: (id: string) => string): string {
  const agents = encounter.party.length === 1 ? "1 agente" : `${encounter.party.length} agentes`;
  const nex = partyNex(encounter);
  const threats = encounter.threats.map((t) => `${t.count}× ${label(t.id)}`).join(", ");
  return `${agents}${nex === undefined ? "" : ` · NEX ${nex}`} contra ${threats || "nenhuma ameaça"}`;
}

function ThreatChoice({
  threats,
  value,
  label,
  onPick,
}: {
  threats: string[];
  value: string;
  label: (id: string) => string;
  onPick: (id: string) => void;
}) {
  if (threats.length < 2) return null;
  return (
    <ToggleGroup.Root
      type="single"
      value={value}
      onValueChange={(id) => id && onPick(id)}
      aria-label="Ameaça que varia"
      className="flex flex-wrap gap-1"
    >
      {threats.map((id) => (
        <ToggleGroup.Item
          key={id}
          value={id}
          className="min-h-8 cursor-pointer rounded-sm border border-line-strong px-2 text-label text-ink transition-colors hover:border-ink data-[state=on]:border-ink data-[state=on]:bg-ink data-[state=on]:text-bg max-sm:min-h-11"
        >
          {label(id)}
        </ToggleGroup.Item>
      ))}
    </ToggleGroup.Root>
  );
}

/** One what-if curve: the model asked for every variant at once by POST /encounter/sweep. */
function Sweep({
  api,
  encounter,
  vary,
  current,
  title,
  xName,
}: {
  api: TpkApi;
  encounter: Encounter;
  vary: SweepVary;
  current?: number;
  title: string;
  xName: (x: number) => string;
}) {
  const sweep = useQuery({
    queryKey: ["sweep", api.mocked, JSON.stringify(encounter), vary],
    queryFn: ({ signal }) => api.sweep({ ...encounter, vary }, signal),
    staleTime: Infinity,
    retry: false,
  });
  if (sweep.isError)
    return <Empty title={title} text="O servidor ainda não responde a variações." />;
  if (!sweep.data) return <Empty title={title} text="Calculando…" />;
  const points = sweep.data.points;
  return (
    <SweepChart
      title={title}
      points={points}
      current={currentPoint(points, current)}
      xName={xName}
    />
  );
}

function SimulationCharts({
  state,
  model,
}: {
  state: SimulationState;
  model: { tpk?: number; death?: number };
}) {
  if (state.status !== "done")
    return (
      <p>Depois de simular aparecem aqui as rodadas, quem cai e o modelo contra a simulação.</p>
    );
  const { simulation } = state;
  return (
    <div className="grid gap-x-[var(--gutter)] gap-y-8 lg:grid-cols-3">
      {model.tpk !== undefined && model.death !== undefined && (
        <ComparisonChart model={{ tpk: model.tpk, death: model.death }} simulation={simulation} />
      )}
      {simulation.rounds_histogram && (
        <HistogramChart
          title="Rodadas por combate"
          rows={roundsRows(simulation)}
          xName={(x) => `${x} rodadas`}
        />
      )}
      {simulation.downed_histogram && (
        <HistogramChart
          title="Agentes caídos por combate"
          rows={downedRows(simulation)}
          xName={(x) => `${x} caídos`}
        />
      )}
    </div>
  );
}

export function Empty({ title, text }: { title: string; text: string }) {
  return (
    <div className="grid content-start gap-3">
      <p className={micro}>{title}</p>
      <p className="text-small text-muted">{text}</p>
    </div>
  );
}
