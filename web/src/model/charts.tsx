import type { ReactNode } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ErrorBar,
  LabelList,
  Line,
  LineChart,
  ReferenceDot,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { CalibrationPoint, ModelReport, Simulation, SweepPoint } from "../api/types";
import { cn } from "../shared/cn";
import { formatCount, formatPercent } from "../shared/format";
import { micro } from "../shared/ui";
import { histogramShares, percentTicks, type ContributionRow } from "./chartData";

// The project's thin layer over Recharts: every chart on the statistics screen and in the
// presentation, in the app's tokens, each with its numbers as a table behind a "números" toggle,
// so a screen reader (and a test) reads what the picture draws.

export type ChartScale = "screen" | "projector";

const FONT: Record<ChartScale, number> = { screen: 14, projector: 20 };

const tick = (scale: ChartScale) => ({ fill: "var(--muted)", fontSize: FONT[scale] });
const axis = { stroke: "var(--line-strong)", tickLine: false } as const;
const grid = <CartesianGrid stroke="var(--chart-grid)" strokeDasharray="0" vertical={false} />;
const tooltipLook = {
  cursor: { fill: "var(--chart-grid)", stroke: "var(--line-strong)" },
  contentStyle: {
    background: "var(--bg)",
    border: "1px solid var(--line-strong)",
    borderRadius: 2,
    color: "var(--ink)",
    fontSize: 14,
  },
  labelStyle: { color: "var(--muted)" },
  itemStyle: { color: "var(--ink)" },
};
const percent = (value: number) => formatPercent(value);
const signed = (value: number) =>
  `${value > 0 ? "+" : value < 0 ? "−" : ""}${Math.abs(value).toFixed(2).replace(".", ",")}`;

/** A titled chart with an optional legend row and its table behind a toggle. */
export function ChartCard({
  title,
  legend,
  table,
  className,
  children,
}: {
  title: string;
  legend?: ReactNode;
  table: ReactNode;
  className?: string;
  children: ReactNode;
}) {
  return (
    <div className={cn("grid min-w-0 content-start gap-3", className)}>
      <div className="grid gap-1">
        <p className={micro}>{title}</p>
        {legend && <p className="flex flex-wrap gap-x-4 text-small text-muted">{legend}</p>}
      </div>
      <div aria-hidden="true">{children}</div>
      {table}
    </div>
  );
}

/** A legend key: a short mark in the entity's colour and its name in the text ink. */
export function Key({ color, label, dashed }: { color: string; label: string; dashed?: boolean }) {
  return (
    <span className="inline-flex items-center gap-1.5">
      <span
        className={cn("inline-block w-4", dashed ? "border-t-2 border-dashed" : "h-2.5")}
        style={dashed ? { borderColor: color } : { background: color }}
        aria-hidden="true"
      />
      {label}
    </span>
  );
}

function HiddenTable({
  caption,
  head,
  rows,
}: {
  caption: string;
  head: string[];
  rows: Array<Array<string | number>>;
}) {
  return (
    <details className="text-small text-muted">
      <summary className="inline-flex min-h-11 cursor-pointer items-center hover:text-ink">
        números
      </summary>
      <table className="w-full border-collapse font-mono">
        <caption className="sr-only">{caption}</caption>
        <thead>
          <tr>
            {head.map((cell) => (
              <th key={cell} scope="col" className="py-1 pr-4 text-left font-medium">
                {cell}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={String(row[0])} className="border-t border-line">
              {row.map((cell, i) => (
                <td key={i} className="py-1 pr-4">
                  {cell}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </details>
  );
}

const box = (height: number) => ({
  width: "100%" as const,
  height,
  initialDimension: { width: 640, height },
});

/** What pushed this encounter's risk up (red) or down (blue), in log-odds, largest first. */
export function ContributionChart({
  rows,
  scale = "screen",
}: {
  rows: ContributionRow[];
  scale?: ChartScale;
}) {
  const height = rows.length * (scale === "projector" ? 52 : 36) + 16;
  const labelWidth = scale === "projector" ? 340 : 200;
  // Room past the longest bar on each side for its value label.
  const low = Math.min(0, ...rows.map((row) => row.shap));
  const high = Math.max(0, ...rows.map((row) => row.shap));
  const room = Math.max(0.1, high - low) * 0.4;
  return (
    <ChartCard
      title="Peso de cada fator neste combate"
      legend={
        <>
          <Key color="var(--chart-model)" label="aumenta o risco" />
          <Key color="var(--chart-book)" label="diminui" />
        </>
      }
      table={
        <HiddenTable
          caption="Contribuição de cada fator (SHAP, log-odds)"
          head={["Fator", "Contribuição"]}
          rows={rows.map((row) => [row.label, signed(row.shap)])}
        />
      }
    >
      <ResponsiveContainer {...box(height)}>
        <BarChart data={rows} layout="vertical" margin={{ left: 0, right: 8, top: 0, bottom: 0 }}>
          <XAxis type="number" hide domain={[low - room, high + room]} />
          <YAxis
            type="category"
            dataKey="label"
            width={labelWidth}
            tick={tick(scale)}
            {...axis}
            axisLine={false}
          />
          <ReferenceLine x={0} stroke="var(--line-strong)" />
          <Bar
            dataKey="shap"
            radius={2}
            barSize={scale === "projector" ? 30 : 20}
            isAnimationActive={false}
          >
            {rows.map((row) => (
              <Cell
                key={row.label}
                fill={row.shap >= 0 ? "var(--chart-model)" : "var(--chart-book)"}
              />
            ))}
            <LabelList dataKey="shap" content={(props) => <EndLabel {...props} scale={scale} />} />
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </ChartCard>
  );
}

/** A bar's value past its outer end: right of a bar that goes up, left of one that goes down. */
function EndLabel({
  x,
  y,
  width,
  height,
  value,
  scale,
}: {
  x?: number | string;
  y?: number | string;
  width?: number | string;
  height?: number | string;
  value?: unknown;
  scale: ChartScale;
}) {
  const [left, top, w, h, v] = [x, y, width, height, value].map(Number) as [
    number,
    number,
    number,
    number,
    number,
  ];
  const up = v >= 0;
  const edge = up ? Math.max(left, left + w) + 6 : Math.min(left, left + w) - 6;
  return (
    <text
      x={edge}
      y={top + h / 2}
      dominantBaseline="central"
      textAnchor={up ? "start" : "end"}
      fill="var(--ink)"
      fontSize={FONT[scale]}
      fontFamily="var(--font-mono)"
    >
      {signed(v)}
    </text>
  );
}

/** One model line over a sweep: P(TPK) at each value of x, the current encounter ringed. */
export function SweepChart({
  title,
  points,
  current,
  xName,
}: {
  title: string;
  points: SweepPoint[];
  current?: SweepPoint;
  /** How a tooltip and the table name an x value: "3 ameaças", "NEX 25". */
  xName: (x: number) => string;
}) {
  const outside = points.some((point) => !point.in_training_range);
  return (
    <ChartCard
      title={title}
      legend={
        <>
          <Key color="var(--chart-model)" label="modelo" />
          {outside && <span>○ fora do treino</span>}
        </>
      }
      table={
        <HiddenTable
          caption={`${title}: chance de TPK pelo modelo`}
          head={["Valor", "TPK", "No treino"]}
          rows={points.map((p) => [
            xName(p.x),
            percent(p.p_tpk),
            p.in_training_range ? "sim" : "não",
          ])}
        />
      }
    >
      <ResponsiveContainer {...box(220)}>
        <LineChart data={points} margin={{ left: 0, right: 16, top: 12, bottom: 0 }}>
          {grid}
          <XAxis dataKey="x" tick={tick("screen")} {...axis} />
          <YAxis
            domain={[0, 1]}
            ticks={[0, 0.25, 0.5, 0.75, 1]}
            tickFormatter={percent}
            tick={tick("screen")}
            width={48}
            {...axis}
            axisLine={false}
          />
          <Tooltip
            {...tooltipLook}
            labelFormatter={(x) => xName(Number(x))}
            formatter={(value) => [percent(Number(value)), "TPK"]}
          />
          <Line
            dataKey="p_tpk"
            stroke="var(--chart-model)"
            strokeWidth={2}
            isAnimationActive={false}
            dot={(props: { cx?: number; cy?: number; index?: number }) => (
              <circle
                key={props.index}
                cx={props.cx}
                cy={props.cy}
                r={4}
                stroke="var(--chart-model)"
                strokeWidth={2}
                fill={
                  points[props.index ?? 0]?.in_training_range ? "var(--chart-model)" : "var(--bg)"
                }
              />
            )}
          />
          {current && (
            <ReferenceDot
              x={current.x}
              y={current.p_tpk}
              r={9}
              fill="none"
              stroke="var(--ink)"
              strokeWidth={2}
              label={{
                value: `agora ${percent(current.p_tpk)}`,
                position: "top",
                fill: "var(--ink)",
                fontSize: 14,
                offset: 14,
              }}
            />
          )}
        </LineChart>
      </ResponsiveContainer>
    </ChartCard>
  );
}

/** A simulation histogram as shares of all runs: one neutral bar per value. */
export function HistogramChart({
  title,
  rows,
  xName,
}: {
  title: string;
  rows: Array<{ x: number; share: number }>;
  xName: (x: number) => string;
}) {
  const ticks = percentTicks(Math.max(0, ...rows.map((row) => row.share)));
  return (
    <ChartCard
      title={title}
      table={
        <HiddenTable
          caption={title}
          head={["Valor", "Parte dos combates"]}
          rows={rows.map((row) => [xName(row.x), percent(row.share)])}
        />
      }
    >
      <ResponsiveContainer {...box(200)}>
        <BarChart data={rows} margin={{ left: 0, right: 8, top: 8, bottom: 0 }} barCategoryGap={2}>
          {grid}
          <XAxis dataKey="x" tick={tick("screen")} {...axis} />
          <YAxis
            domain={[0, ticks.at(-1) ?? 1]}
            ticks={ticks}
            tickFormatter={percent}
            tick={tick("screen")}
            width={48}
            {...axis}
            axisLine={false}
          />
          <Tooltip
            {...tooltipLook}
            labelFormatter={(x) => xName(Number(x))}
            formatter={(value) => [percent(Number(value)), "dos combates"]}
          />
          <Bar
            dataKey="share"
            fill="var(--chart-sim)"
            fillOpacity={0.8}
            radius={[2, 2, 0, 0]}
            isAnimationActive={false}
          />
        </BarChart>
      </ResponsiveContainer>
    </ChartCard>
  );
}

export const roundsRows = (simulation: Simulation) =>
  histogramShares(simulation.rounds_histogram ?? [], "rounds");
export const downedRows = (simulation: Simulation) =>
  histogramShares(simulation.downed_histogram ?? [], "downed");

/** The model's two chances beside the simulation's, the simulation with its 95% interval. */
export function ComparisonChart({
  model,
  simulation,
}: {
  model: { tpk: number; death: number };
  simulation: Simulation;
}) {
  const interval = (p: Simulation["p_tpk"]) => [
    p.value - (p.low ?? p.value),
    (p.high ?? p.value) - p.value,
  ];
  const rows = [
    {
      name: "TPK",
      model: model.tpk,
      sim: simulation.p_tpk.value,
      error: interval(simulation.p_tpk),
    },
    {
      name: "Alguma morte",
      model: model.death,
      sim: simulation.p_any_death.value,
      error: interval(simulation.p_any_death),
    },
  ];
  return (
    <ChartCard
      title="Modelo contra simulação"
      legend={
        <>
          <Key color="var(--chart-model)" label="modelo" />
          <Key color="var(--chart-sim)" label={`simulação (${formatCount(simulation.n)})`} />
        </>
      }
      table={
        <HiddenTable
          caption="Modelo contra simulação"
          head={["Chance", "Modelo", "Simulação"]}
          rows={rows.map((row) => [row.name, percent(row.model), percent(row.sim)])}
        />
      }
    >
      <ResponsiveContainer {...box(200)}>
        <BarChart data={rows} margin={{ left: 0, right: 8, top: 8, bottom: 0 }} barGap={2}>
          {grid}
          <XAxis dataKey="name" tick={tick("screen")} {...axis} />
          <YAxis
            domain={[0, 1]}
            tickFormatter={percent}
            tick={tick("screen")}
            width={48}
            {...axis}
            axisLine={false}
          />
          <Tooltip {...tooltipLook} formatter={(value) => percent(Number(value))} />
          <Bar
            dataKey="model"
            name="modelo"
            fill="var(--chart-model)"
            radius={[2, 2, 0, 0]}
            isAnimationActive={false}
          />
          <Bar
            dataKey="sim"
            name="simulação"
            fill="var(--chart-sim)"
            radius={[2, 2, 0, 0]}
            isAnimationActive={false}
          >
            <ErrorBar dataKey="error" stroke="var(--muted)" width={8} strokeWidth={2} />
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </ChartCard>
  );
}

/** Predicted against observed TPK rate by band: the closer to the diagonal, the more honest. */
export function CalibrationChart({
  calibration,
}: {
  calibration: NonNullable<ModelReport["calibration"]>;
}) {
  const series: Array<{ key: string; label: string; color: string; points: CalibrationPoint[] }> = [
    {
      key: "book",
      label: "regra do livro",
      color: "var(--chart-book)",
      points: calibration.rulebook ?? [],
    },
    {
      key: "model",
      label: "modelo",
      color: "var(--chart-model)",
      points: calibration.boosting_calibrated ?? [],
    },
  ];
  return (
    <ChartCard
      title="Calibração do modelo"
      legend={
        <>
          {series.map((s) => (
            <Key key={s.key} color={s.color} label={s.label} />
          ))}
          <Key color="var(--muted)" label="perfeito" dashed />
        </>
      }
      table={
        <HiddenTable
          caption="Calibração: TPK previsto contra TPK visto no teste"
          head={["Série", "Previsto", "Visto"]}
          rows={series.flatMap((s) =>
            s.points.map((p) => [
              `${s.label} ${percent(p.predicted)}`,
              percent(p.predicted),
              percent(p.observed),
            ]),
          )}
        />
      }
    >
      <ResponsiveContainer {...box(320)}>
        <LineChart margin={{ left: 0, right: 16, top: 8, bottom: 16 }}>
          <CartesianGrid stroke="var(--chart-grid)" />
          <XAxis
            type="number"
            dataKey="predicted"
            domain={[0, 1]}
            ticks={[0, 0.25, 0.5, 0.75, 1]}
            tickFormatter={percent}
            tick={tick("screen")}
            {...axis}
            label={{
              value: "previsto",
              position: "insideBottom",
              offset: -10,
              fill: "var(--muted)",
              fontSize: 13,
            }}
          />
          <YAxis
            type="number"
            dataKey="observed"
            domain={[0, 1]}
            ticks={[0, 0.25, 0.5, 0.75, 1]}
            tickFormatter={percent}
            tick={tick("screen")}
            width={48}
            {...axis}
          />
          <ReferenceLine
            segment={[
              { x: 0, y: 0 },
              { x: 1, y: 1 },
            ]}
            stroke="var(--muted)"
            strokeDasharray="5 5"
          />
          <Tooltip
            {...tooltipLook}
            labelFormatter={(x) => `previsto ${percent(Number(x))}`}
            formatter={(value, name) => [percent(Number(value)), name]}
          />
          {series.map((s) => (
            <Line
              key={s.key}
              data={s.points}
              dataKey="observed"
              name={s.label}
              stroke={s.color}
              strokeWidth={2}
              dot={{ r: 4, fill: s.color, stroke: "var(--bg)", strokeWidth: 2 }}
              isAnimationActive={false}
            />
          ))}
        </LineChart>
      </ResponsiveContainer>
    </ChartCard>
  );
}

/** How much each feature moves the model on average, the biggest first. */
export function ImportanceChart({
  importance,
}: {
  importance: NonNullable<ModelReport["importance"]>;
}) {
  const rows = importance.slice(0, 8);
  return (
    <ChartCard
      title="Fatores que o modelo mais usa"
      table={
        <HiddenTable
          caption="Importância média de cada fator"
          head={["Fator", "Importância"]}
          rows={rows.map((row) => [row.label, row.value.toFixed(2).replace(".", ",")])}
        />
      }
    >
      <ResponsiveContainer {...box(rows.length * 40 + 8)}>
        <BarChart data={rows} layout="vertical" margin={{ left: 0, right: 48, top: 0, bottom: 0 }}>
          <XAxis type="number" hide />
          <YAxis
            type="category"
            dataKey="label"
            width={220}
            tick={tick("screen")}
            {...axis}
            axisLine={false}
          />
          <Bar
            dataKey="value"
            fill="var(--chart-model)"
            radius={2}
            barSize={20}
            isAnimationActive={false}
          >
            <LabelList
              dataKey="value"
              position="right"
              formatter={(value) => Number(value).toFixed(2).replace(".", ",")}
              style={{ fill: "var(--ink)", fontSize: 14, fontFamily: "var(--font-mono)" }}
            />
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </ChartCard>
  );
}

/** ROC-AUC on the test set as the training set grows: the model against a logistic baseline. */
export function LearningCurveChart({
  curve,
}: {
  curve: NonNullable<ModelReport["learning_curve"]>;
}) {
  const last = curve.at(-1);
  const rowsLabel = (rows: number) =>
    rows >= 1000 ? `${formatCount(Math.round(rows / 1000))} mil` : formatCount(rows);
  const auc = (value: number) => value.toFixed(2).replace(".", ",");
  return (
    <ChartCard
      title="Curva de aprendizado do modelo"
      legend={
        <>
          <Key color="var(--chart-model)" label="modelo" />
          <Key color="var(--chart-logistic)" label="regressão logística" dashed />
        </>
      }
      table={
        <HiddenTable
          caption="ROC-AUC no teste pelo tamanho do treino"
          head={["Combates no treino", "Modelo", "Regressão logística"]}
          rows={curve.map((row) => [formatCount(row.rows), auc(row.model), auc(row.logistic)])}
        />
      }
    >
      <ResponsiveContainer {...box(320)}>
        <LineChart data={curve} margin={{ left: 0, right: 64, top: 8, bottom: 16 }}>
          {grid}
          <XAxis
            dataKey="rows"
            type="number"
            scale="log"
            domain={["dataMin", "dataMax"]}
            ticks={curve.map((row) => row.rows)}
            tickFormatter={rowsLabel}
            tick={tick("screen")}
            {...axis}
            label={{
              value: "combates no treino",
              position: "insideBottom",
              offset: -10,
              fill: "var(--muted)",
              fontSize: 13,
            }}
          />
          <YAxis
            domain={["auto", 1]}
            tickFormatter={auc}
            tick={tick("screen")}
            width={48}
            {...axis}
            axisLine={false}
          />
          <Tooltip
            {...tooltipLook}
            labelFormatter={(x) => `${formatCount(Number(x))} combates`}
            formatter={(value, name) => [auc(Number(value)), name]}
          />
          <Line
            dataKey="model"
            name="modelo"
            stroke="var(--chart-model)"
            strokeWidth={2}
            dot={{ r: 3 }}
            isAnimationActive={false}
          />
          <Line
            dataKey="logistic"
            name="regressão logística"
            stroke="var(--chart-logistic)"
            strokeWidth={2}
            strokeDasharray="6 4"
            dot={{ r: 3 }}
            isAnimationActive={false}
          />
          {last && (
            <>
              <ReferenceDot
                x={last.rows}
                y={last.model}
                r={0}
                label={{ value: "modelo", position: "right", fill: "var(--ink)", fontSize: 13 }}
              />
              <ReferenceDot
                x={last.rows}
                y={last.logistic}
                r={0}
                label={{ value: "logística", position: "right", fill: "var(--ink)", fontSize: 13 }}
              />
            </>
          )}
        </LineChart>
      </ResponsiveContainer>
    </ChartCard>
  );
}
