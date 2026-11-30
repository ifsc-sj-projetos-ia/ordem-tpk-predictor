import { useQuery } from "@tanstack/react-query";
import { BookOpen, GraduationCap } from "lucide-react";
import type { ModelMetric, TpkApi } from "../api/types";
import { cn } from "../shared/cn";
import { formatCount } from "../shared/format";
import { Hint, micro, PanelBlock } from "../shared/ui";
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
    plain: "Distância média até a simulação. Menor é melhor.",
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
      <PanelBlock icon={BookOpen} short="Contra o livro" title="Contra o livro">
        {data.trained_on && (
          <p className="text-small text-muted tabular-nums">
            {formatCount(data.trained_on.train_encounters)} combates de treino ·{" "}
            {formatCount(data.trained_on.test_encounters)} de teste
          </p>
        )}
        {data.metrics && <MetricsTable metrics={data.metrics} />}
        {data.calibration && <CalibrationChart calibration={data.calibration} />}
      </PanelBlock>
      <PanelBlock icon={GraduationCap} short="Aprendizado" title="Aprendizado">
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
        <caption className="sr-only">Modelo contra a regra do livro</caption>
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
            // What the measure means waits behind its info mark, so the table is only numbers.
            return (
              <tr key={key} className="border-b border-line align-middle">
                <th scope="row" className="py-2 pr-3 text-small font-semibold whitespace-nowrap">
                  <span className="inline-flex items-center gap-1">
                    {name}
                    <Hint label={`${name}: o que mede`} text={plain} />
                  </span>
                </th>
                {metrics.map((m) => (
                  <td
                    key={m.model}
                    className={cn(
                      "figure px-2 py-2 text-right text-[22px] whitespace-nowrap",
                      m.model === best ? "text-ink" : "font-medium text-muted",
                    )}
                  >
                    {metricText(key, m[key])}
                  </td>
                ))}
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
