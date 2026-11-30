import { useQuery } from "@tanstack/react-query";
import { useEffect, type ReactNode } from "react";
import { Link } from "react-router";
import type { ModelMetric, TpkApi } from "../api/types";
import { cn } from "../shared/cn";
import { formatCount } from "../shared/format";
import { TopBar } from "../shared/TopBar";
import { micro } from "../shared/ui";
import { useBackend } from "../shared/useBackend";
import { bestModel, type MetricKey } from "./chartData";
import { CalibrationChart, ImportanceChart, LearningCurveChart } from "./charts";
import { EncounterStats } from "./EncounterStats";

const heading = "font-display text-[clamp(22px,2.2vw,32px)] leading-none font-black uppercase";

/** /modelo: the calculator's encounter explained, then how the trained model does overall. */
export function ModelPage() {
  const backend = useBackend();
  useEffect(() => {
    document.title = "Ordem · TPK: o modelo de risco por dentro";
  }, []);
  return (
    <>
      <TopBar mocked={backend.status === "ready" && backend.api.mocked} />
      <section
        className="hero model h-auto min-h-svh pt-[calc(var(--nav)+32px)] pb-8 max-lg:h-auto"
        data-enter
        aria-labelledby="model-title"
      >
        <div className="wrap h-auto">
          <div className="hero-text grid gap-6">
            <h1
              id="model-title"
              className="font-display text-[clamp(40px,5vw,76px)] leading-none font-black uppercase"
            >
              Modelo de risco de TPK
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
      {backend.status === "ready" && <ModelReportView api={backend.api} />}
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

/** The training report in two sections: the model against the rulebook, then what it learned. */
export function ModelReportView({ api }: { api: TpkApi }) {
  const report = useQuery({
    queryKey: ["model-report", api.mocked],
    queryFn: () => api.model(),
    staleTime: Infinity,
    retry: false,
  });
  const data = report.data;
  return (
    <>
      <TrainingSection id="training-h" title="Modelo contra o livro">
        {report.isError && (
          <p className="text-muted">O servidor ainda não publica as métricas do treino.</p>
        )}
        {!data && !report.isError && <p className="text-muted">Carregando…</p>}
        {data?.trained_on && (
          <p className="max-w-[70ch] text-body">
            Treinado em {formatCount(data.trained_on.train_encounters)} combates simulados e medido
            em {formatCount(data.trained_on.test_encounters)} que ele nunca viu.
          </p>
        )}
        <div className="grid gap-x-[var(--gutter)] gap-y-8 lg:grid-cols-2">
          {data?.metrics && <MetricsTable metrics={data.metrics} />}
          {data?.calibration && <CalibrationChart calibration={data.calibration} />}
        </div>
      </TrainingSection>
      <TrainingSection id="learned-h" title="O que o modelo aprendeu">
        <div className="grid gap-x-[var(--gutter)] gap-y-8 lg:grid-cols-2">
          {data?.importance && <ImportanceChart importance={data.importance} />}
          {data?.learning_curve && <LearningCurveChart curve={data.learning_curve} />}
        </div>
        <Link to="/" className="btn btn--primary justify-self-start">
          Montar outro combate
        </Link>
      </TrainingSection>
    </>
  );
}

function TrainingSection({
  id,
  title,
  children,
}: {
  id: string;
  title: string;
  children: ReactNode;
}) {
  return (
    <section className="model border-t border-line" aria-labelledby={id}>
      <div className="wrap grid content-start gap-8">
        <h2 id={id} className={heading}>
          {title}
        </h2>
        {children}
      </div>
    </section>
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
                className={cn(micro, "px-2 py-2 text-right font-medium sm:px-4")}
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
                      "px-2 py-3 text-right font-mono text-[18px] whitespace-nowrap tabular-nums sm:px-4 sm:text-[22px]",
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
