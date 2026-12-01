import * as ToggleGroup from "@radix-ui/react-toggle-group";
import { useQuery } from "@tanstack/react-query";
import { Dices, EyeOff, GitFork, Scale } from "lucide-react";
import { useState } from "react";
import type {
  Catalog,
  Encounter,
  ModelEstimate,
  Prediction,
  SweepVary,
  TpkApi,
} from "../api/types";
import type { SimulationState } from "../calculator/usePrediction";
import { cn } from "../shared/cn";
import { micro, PanelBlock } from "../shared/ui";
import { contributionRows, currentPoint, partyNex, sweptThreat, waterfallSteps } from "./chartData";
import {
  ComparisonChart,
  ContributionChart,
  downedRows,
  HistogramChart,
  roundsRows,
  SweepChart,
} from "./charts";
import { Waterfall } from "./Waterfall";

export const SWEEP_MAX = 8;
// The sweep chart's plot plus its title and legend rows, so the placeholder holds its place.
const SWEEP_HEIGHT = 276;

// What the simulator still leaves out (docs/adr/0009, "Fica de fora"; README, ameaças aproximadas).
const NOT_SIMULATED = [
  "Posicionamento, cobertura e flanco",
  "Manobras: derrubar, empurrar, desarmar",
  "Poderes sociais e de investigação",
  "Habilidades especiais das ameaças de VD 180+ (aproximadas)",
];

interface EncounterStatsProps {
  api: TpkApi;
  catalog: Catalog;
  encounter: Encounter;
  prediction?: Prediction;
  simulation: SimulationState;
}

/** The "Por quê" tab: what weighed in this fight, what-if curves and the simulation's spread. */
export function EncounterStats({
  api,
  catalog,
  encounter,
  prediction,
  simulation,
}: EncounterStatsProps) {
  const answer = prediction?.valid ? prediction : undefined;
  const label = (id?: string) => catalog.threats.find((t) => t.id === id)?.label ?? id ?? "";
  // Nothing to explain yet: the empty picks box on the left already says what to do.
  if (!encounter.threats.length) return null;
  return (
    <div className="@container grid gap-8">
      <PanelBlock icon={Scale} short="Por quê" title="Como o modelo chegou nesse número">
        <Explanation model={answer?.model} />
      </PanelBlock>
      <PanelBlock icon={GitFork} short="E se" title="E se">
        <div className="grid gap-x-6 gap-y-8 @min-[34rem]:grid-cols-2">
          <ThreatSweep api={api} encounter={encounter} label={label} />
          <Sweep
            api={api}
            encounter={encounter}
            vary={{ kind: "nex" }}
            current={partyNex(encounter)}
            title="Risco por NEX"
            xName={(x) => `NEX ${x}`}
          />
        </div>
      </PanelBlock>
      <PanelBlock icon={Dices} short="Simulação" title="Simulação">
        <SimulationCharts state={simulation} prediction={answer} />
        <NotSimulated />
      </PanelBlock>
    </div>
  );
}

function ThreatSweep({
  api,
  encounter,
  label,
}: {
  api: TpkApi;
  encounter: Encounter;
  label: (id?: string) => string;
}) {
  const [picked, setPicked] = useState<string>();
  const threatId = encounter.threats.some((t) => t.id === picked) ? picked : sweptThreat(encounter);
  if (!threatId) return null;
  return (
    // The chips go under the chart, so both what-if charts start on the same line.
    <div className="grid min-w-0 content-start gap-3">
      <Sweep
        api={api}
        encounter={encounter}
        vary={{ kind: "threat_count", id: threatId, max: SWEEP_MAX }}
        current={encounter.threats.find((t) => t.id === threatId)?.count}
        title={`Risco com mais ${label(threatId)}`}
        xName={(x) => `${x}× ${label(threatId)}`}
      />
      <ThreatChoice
        threats={encounter.threats.map((t) => t.id)}
        value={threatId}
        label={label}
        onPick={setPicked}
      />
    </div>
  );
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
          className="min-h-8 max-w-full cursor-pointer truncate rounded-full border border-line-strong px-3 text-small text-ink transition-colors hover:border-danger data-[state=on]:border-danger data-[state=on]:bg-accent data-[state=on]:text-white max-sm:min-h-11"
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
  if (sweep.isError) return <Placeholder title={title} text="Sem resposta." />;
  if (!sweep.data) return <Placeholder title={title} text="Calculando…" busy />;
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

/** The waterfall when the server sends the base rate, else the plain contribution bars. */
function Explanation({ model }: { model?: ModelEstimate }) {
  if (model?.available === false) return <Empty text="Modelo indisponível." />;
  const steps = model && waterfallSteps(model);
  if (steps && model?.p_tpk) return <Waterfall steps={steps} final={model.p_tpk.value} />;
  if (model?.contributions?.length)
    return <ContributionChart rows={contributionRows(model.contributions)} />;
  return <Empty text="Calculando…" />;
}

function SimulationCharts({
  state,
  prediction,
}: {
  state: SimulationState;
  prediction?: Prediction;
}) {
  if (state.status !== "done")
    return <Empty text={state.status === "running" ? "Simulando…" : "Sem simulação ainda."} />;
  const { simulation } = state;
  const tpk = prediction?.model?.p_tpk?.value;
  const death = prediction?.model?.p_any_death?.value;
  return (
    <div className="grid gap-x-6 gap-y-8 @min-[34rem]:grid-cols-2">
      {tpk !== undefined && death !== undefined && (
        <ComparisonChart model={{ tpk, death }} simulation={simulation} />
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

function NotSimulated() {
  return (
    <details className="text-small text-muted">
      <summary className="inline-flex min-h-9 cursor-pointer items-center gap-1.5 hover:text-ink">
        <EyeOff className="size-4" strokeWidth={1.6} aria-hidden="true" />
        Fora da simulação
      </summary>
      <ul className="grid list-disc gap-1 pt-1 pl-5 text-ink">
        {NOT_SIMULATED.map((item) => (
          <li key={item}>{item}</li>
        ))}
      </ul>
    </details>
  );
}

/** A chart's place while it loads or when it cannot draw: its title and one short line. */
function Placeholder({ title, text, busy }: { title: string; text: string; busy?: boolean }) {
  return (
    <div className="grid min-w-0 content-start gap-3" style={{ minHeight: SWEEP_HEIGHT }}>
      <p className={micro}>{title}</p>
      <p className={cn("text-small text-muted", busy && "animate-pulse")}>{text}</p>
    </div>
  );
}

export function Empty({ text }: { text: string }) {
  return <p className="text-small text-muted">{text}</p>;
}
