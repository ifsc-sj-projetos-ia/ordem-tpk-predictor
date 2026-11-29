import type { Notice, Prediction, Simulation } from "../api/types";
import {
  formatCount,
  formatElapsed,
  formatInterval,
  formatPercent,
  perHundred,
} from "../shared/format";
import { RiskBar } from "../shared/RiskBar";
import { verdictFor } from "../shared/risk";
import { SIMULATION_COUNT, type PredictionState, type SimulationState } from "./usePrediction";

interface ResultPanelProps {
  prediction: PredictionState;
  simulation: SimulationState;
  onSimulate: () => void;
}

/** The prediction on screen: the last answer, kept (dimmed) while the next one loads. */
function shownPrediction(state: PredictionState): Prediction | undefined {
  if (state.status === "ready") return state.prediction;
  if (state.status === "loading") return state.previous;
  return undefined;
}

export function ResultPanel({ prediction, simulation, onSimulate }: ResultPanelProps) {
  const shown = shownPrediction(prediction);
  const valid = shown?.valid === true;
  const tpk = valid ? shown.model?.p_tpk?.value : undefined;
  const death = valid ? shown.model?.p_any_death?.value : undefined;
  const verdict = tpk === undefined ? undefined : verdictFor(tpk);
  const simulationRunning = simulation.status === "running";

  return (
    <section
      className="calc__result result block"
      aria-labelledby="result-h"
      data-busy={prediction.status === "loading" || undefined}
      data-verdict={verdict?.id}
    >
      <div className="block__head">
        <h2 id="result-h" className="micro">
          Risco de TPK
        </h2>
        <span className="micro">Todos caídos ao mesmo tempo</span>
      </div>
      <div className="result__main" data-verdict={verdict?.id} aria-live="polite">
        <p className="result__pct num">{tpk === undefined ? "—" : formatPercent(tpk)}</p>
        <p className="result__verdict">{verdict?.label ?? emptyVerdict(prediction, shown)}</p>
      </div>
      <RiskBar value={tpk ?? 0} />
      <p className="result__per">{tpk === undefined ? " " : perHundred(tpk)}</p>

      <dl className="result__rows">
        <div>
          <dt>Pelo menos uma morte</dt>
          <dd className="num">{death === undefined ? "—" : formatPercent(death)}</dd>
        </div>
        {valid && shown.book && (
          <div>
            <dt>Livro</dt>
            <dd>
              <span className="book-chip">
                {shown.book.label} · VD {shown.book.vd_sum} / NEX {shown.book.nex_sum}
              </span>
            </dd>
          </div>
        )}
      </dl>

      <ul className="notices">
        {noticesFor(shown, simulation).map((notice) => (
          <li key={notice.id}>{notice.text}</li>
        ))}
      </ul>

      <div className="confirm">
        <button
          type="button"
          className="btn btn--primary confirm__btn"
          onClick={onSimulate}
          disabled={!valid || simulationRunning}
        >
          {simulationRunning
            ? "Simulando…"
            : `Confirmar com ${formatCount(SIMULATION_COUNT)} simulações`}
        </button>
        <SimulationLine state={simulation} />
      </div>

      <details className="limits">
        <summary>O que não é simulado</summary>
        <ul>
          <li>Rituais e Sanidade</li>
          <li>Poderes de classe e trilhas</li>
          <li>Posicionamento, cobertura e flanco</li>
          <li>Reações: bloqueio, contra-ataque e esquiva</li>
          <li>Surpresa</li>
        </ul>
      </details>
    </section>
  );
}

function emptyVerdict(state: PredictionState, shown: Prediction | undefined): string {
  if (state.status === "error") return "Sem resposta do servidor";
  if (shown && !shown.valid)
    return shown.problems.length === 1 ? "Corrija o campo marcado" : "Corrija os campos marcados";
  if (shown?.model && !shown.model.available) return "Modelo indisponível";
  return "Calculando…";
}

function SimulationLine({ state }: { state: SimulationState }) {
  if (state.status === "error")
    return <p className="sim sim--error">A simulação falhou. Tente de novo.</p>;
  if (state.status !== "done")
    return <p className="sim sim--idle">Monte Carlo ao vivo no servidor</p>;
  const { p_tpk: p, n, elapsed_ms: elapsed } = state.simulation;
  const verdict = verdictFor(p.value);
  return (
    <div className="sim" aria-live="polite">
      <p className="sim__value" data-verdict={verdict.id}>
        <span className="num">{formatPercent(p.value)}</span>
        {p.low !== undefined && p.high !== undefined && (
          <span className="sim__ci num">{formatInterval(p.low, p.high)}</span>
        )}
        <span className="sim__verdict">{verdict.label}</span>
      </p>
      <p className="sim__meta">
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
  if (prediction?.valid && prediction.in_training_range === false && !has("out_of_range"))
    notices.push({
      id: "out_of_range",
      text: "Fora da faixa de treino: confirme com a simulação.",
    });
  if (simulation.status === "done" && simulation.simulation.model_disagrees)
    notices.push({ id: "model_disagrees", text: modelDisagreement(simulation.simulation) });
  return notices;
}

function modelDisagreement(simulation: Simulation): string {
  return `A simulação deu ${formatPercent(simulation.p_tpk.value)}, longe do modelo: confie na simulação.`;
}
