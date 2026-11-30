import { useQuery } from "@tanstack/react-query";
import { Fragment } from "react";
import type { ModelMetric, TpkApi } from "../api/types";
import { cn } from "../shared/cn";
import { formatCount } from "../shared/format";
import { micro, PanelBlock } from "../shared/ui";
import { bestModel, type MetricKey } from "./chartData";
import { CalibrationChart, ImportanceChart, LearningCurveChart } from "./charts";

const METRICS: Array<{ key: MetricKey; name: string; plain: string }> = [
  {
    key: "roc_auc",
    name: "ROC-AUC",
    plain: "Separa combates com TPK dos sem. 1 é perfeito, 0,5 é chute.",
  },
  { key: "brier", name: "Brier", plain: "Erro da chance ao quadrado. Menor é melhor." },
  {
    key: "mae_vs_mc",
    name: "Erro médio",
    plain: "Quanto a chance fica longe da simulação, em média. Menor é melhor.",
  },
];

const decimal = (value: number) => value.toFixed(2).replace(".", ",");
const metricText = (key: MetricKey, value: number) =>
  key === "mae_vs_mc" ? `${Math.round(value * 100)} p.p.` : decimal(value);

/** The "Modelo" tab: the model against the rulebook, then what it learned overall. */
export function ModelReportView({ api }: { api: TpkApi }) {
  const report = useQuery({
    queryKey: ["model-report", api.mocked],
    queryFn: () => api.model(),
    staleTime: Infinity,
    retry: false,
  });
  const data = report.data;
  if (report.isError)
    return (
      <p className="text-small text-muted">O servidor ainda não publica as métricas do treino.</p>
    );
  if (!data) return <p className="animate-pulse text-small text-muted">Carregando as métricas…</p>;
  return (
    <div className="@container grid gap-8">
      <PanelBlock title="Modelo contra o livro">
        {data.trained_on && (
          <p className="text-small text-muted">
            Treinado em {formatCount(data.trained_on.train_encounters)} combates simulados e medido
            em {formatCount(data.trained_on.test_encounters)} que ele nunca viu.
          </p>
        )}
        {data.metrics && <MetricsTable metrics={data.metrics} />}
        {data.calibration && <CalibrationChart calibration={data.calibration} />}
      </PanelBlock>
      <PanelBlock title="O que o modelo aprendeu">
        <div className="grid gap-x-6 gap-y-8 @min-[34rem]:grid-cols-2">
          {data.importance && <ImportanceChart importance={data.importance} />}
          {data.learning_curve && <LearningCurveChart curve={data.learning_curve} />}
        </div>
      </PanelBlock>
    </div>
  );
}

function MetricsTable({ metrics }: { metrics: ModelMetric[] }) {
  return (
    <div className="grid min-w-0 content-start gap-3">
      <table className="w-full border-collapse text-left">
        <caption className={cn(micro, "pb-3 text-left")}>Modelo contra a regra do livro</caption>
        <thead>
          <tr className="border-b border-line-strong">
            <th scope="col" className={cn(micro, "py-2 pr-3 align-bottom font-medium")}>
              Medida
            </th>
            {metrics.map((m) => (
              <th
                key={m.model}
                scope="col"
                className={cn(micro, "px-2 py-2 text-right align-bottom font-medium")}
              >
                {m.label}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {METRICS.map(({ key, name, plain }) => {
            const best = bestModel(metrics, key);
            // The plain line gets a row of its own across the table, so it reads as one line
            // instead of a narrow column of orphan words beside the numbers.
            return (
              <Fragment key={key}>
                <tr className="align-baseline">
                  <th scope="row" className="pt-3 pr-3 text-small font-semibold">
                    {name}
                  </th>
                  {metrics.map((m) => (
                    <td
                      key={m.model}
                      className={cn(
                        "px-2 pt-3 text-right font-mono text-[18px] whitespace-nowrap tabular-nums",
                        m.model === best ? "font-semibold text-ink" : "text-muted",
                      )}
                    >
                      {metricText(key, m[key])}
                    </td>
                  ))}
                </tr>
                <tr className="border-b border-line">
                  <td colSpan={metrics.length + 1} className="pt-1 pb-3 text-small text-muted">
                    {plain}
                  </td>
                </tr>
              </Fragment>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
