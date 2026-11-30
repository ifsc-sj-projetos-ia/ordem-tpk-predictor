import { useQuery } from "@tanstack/react-query";
import { useEffect } from "react";
import type { ModelMetric, TpkApi } from "../api/types";
import { cn } from "../shared/cn";
import { formatCount } from "../shared/format";
import { TopBar } from "../shared/TopBar";
import { micro } from "../shared/ui";
import { useBackend } from "../shared/useBackend";
import { bestModel, type MetricKey } from "./chartData";
import { CalibrationChart, ImportanceChart, LearningCurveChart } from "./charts";
import { Empty, EncounterStats } from "./EncounterStats";

const heading = "font-display text-[clamp(28px,3vw,44px)] leading-none font-black uppercase";

/** /modelo: the calculator's encounter explained, then how the trained model does overall. */
export function ModelPage() {
  const backend = useBackend();
  useEffect(() => {
    document.title = "Ordem · TPK: o modelo por dentro";
  }, []);
  return (
    <>
      <TopBar mocked={backend.status === "ready" && backend.api.mocked} />
      <section
        className="hero model stage h-auto min-h-svh pt-[calc(var(--nav)+32px)] pb-16 max-lg:h-auto"
        data-enter
        aria-labelledby="model-title"
      >
        <div className="wrap h-auto">
          <div className="hero-text grid gap-8">
            <h1 id="model-title" className={heading}>
              Este combate
            </h1>
            {backend.status === "ready" ? (
              <EncounterStats api={backend.api} catalog={backend.catalog} />
            ) : (
              <p className="text-muted" role="status">
                {backend.status === "loading" ? "Carregando…" : "O servidor não respondeu."}
              </p>
            )}
          </div>
        </div>
      </section>
      <section className="model border-t border-line py-16" aria-labelledby="training-h">
        <div className="wrap grid gap-8">
          <h2 id="training-h" className={heading}>
            O treino
          </h2>
          {backend.status === "ready" && <ModelReportView api={backend.api} />}
        </div>
      </section>
    </>
  );
}

const METRICS: Array<{ key: MetricKey; name: string; plain: string }> = [
  {
    key: "roc_auc",
    name: "ROC-AUC",
    plain: "Separa combates com TPK dos sem. 1 é perfeito, 0,5 é chute.",
  },
  { key: "brier", name: "Brier", plain: "Erro da chance ao quadrado. Menor é melhor." },
  {
    key: "mae_vs_mc",
    name: "Erro contra a simulação",
    plain: "Quanto a chance fica longe da simulação, em média. Menor é melhor.",
  },
];

const decimal = (value: number) => value.toFixed(2).replace(".", ",");
const metricText = (key: MetricKey, value: number) =>
  key === "mae_vs_mc" ? `${Math.round(value * 100)} p.p.` : decimal(value);

export function ModelReportView({ api }: { api: TpkApi }) {
  const report = useQuery({
    queryKey: ["model-report", api.mocked],
    queryFn: () => api.model(),
    staleTime: Infinity,
    retry: false,
  });
  if (report.isError)
    return <Empty title="Métricas" text="O servidor ainda não publica as métricas do treino." />;
  if (!report.data) return <p className="text-muted">Carregando…</p>;
  const { trained_on, metrics, calibration, importance, learning_curve } = report.data;
  return (
    <div className="grid gap-12">
      {trained_on && (
        <p className="max-w-[60ch] text-body text-muted">
          Treinado em {formatCount(trained_on.train_encounters)} combates simulados e medido em{" "}
          {formatCount(trained_on.test_encounters)} que ele nunca viu.
        </p>
      )}
      <div className="grid gap-12 lg:grid-cols-2">
        {metrics && <MetricsTable metrics={metrics} />}
        {calibration && <CalibrationChart calibration={calibration} />}
        {importance && <ImportanceChart importance={importance} />}
        {learning_curve && <LearningCurveChart curve={learning_curve} />}
      </div>
    </div>
  );
}

function MetricsTable({ metrics }: { metrics: ModelMetric[] }) {
  return (
    <div className="grid content-start gap-3">
      <table className="w-full border-collapse text-left">
        <caption className={cn(micro, "pb-3 text-left")}>Modelo contra a regra do livro</caption>
        <thead>
          <tr className="border-b border-line-strong">
            <th scope="col" className={cn(micro, "py-2 pr-4 font-medium")}>
              Medida
            </th>
            {metrics.map((m) => (
              <th
                key={m.model}
                scope="col"
                className={cn(micro, "px-4 py-2 text-right font-medium")}
              >
                {m.label}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {METRICS.map(({ key, name, plain }) => {
            const best = bestModel(metrics, key);
            return (
              <tr key={key} className="border-b border-line align-top">
                <th scope="row" className="py-3 pr-4 font-normal">
                  <span className="block font-semibold">{name}</span>
                  <span className="block text-small text-muted">{plain}</span>
                </th>
                {metrics.map((m) => (
                  <td
                    key={m.model}
                    className={cn(
                      "px-4 py-3 text-right font-mono text-[22px] whitespace-nowrap tabular-nums",
                      m.model === best ? "font-semibold text-ink" : "text-muted",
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
