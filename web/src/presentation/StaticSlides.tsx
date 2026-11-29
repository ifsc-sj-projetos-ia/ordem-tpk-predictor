import type { TrainingReport } from "../api/types";
import { formatCount } from "../shared/format";
import { Mark } from "../shared/Mark";
import { metricRows } from "./script";

export interface EncounterPreview {
  title: string;
  summary: string;
}

interface IntroSlideProps {
  status?: string;
  previews?: EncounterPreview[];
  onJump?: (encounter: number) => void;
}

export function IntroSlide({ status, previews = [], onJump }: IntroSlideProps) {
  return (
    <div className="slide slide--intro">
      <div className="intro__text">
        <p className="micro">Ordem Paranormal · 1ª edição</p>
        <h1 id="pres-title" className="slide__title slide__title--xl">
          Risco de TPK em três combates
        </h1>
        <p className="slide__lead">
          O que o livro diz, o que o modelo estima e o que {formatCount(1000)} simulações confirmam.
        </p>
        {status && (
          <p className="slide__status" role="status">
            {status}
          </p>
        )}
      </div>
      {previews.length > 0 ? (
        <ol className="intro__list" aria-label="Combates">
          {previews.map((preview, i) => (
            <li key={preview.title}>
              <button type="button" className="intro__item" onClick={() => onJump?.(i)}>
                <span className="intro__n num">{i + 1}</span>
                <span className="intro__body">
                  <span className="intro__title">{preview.title}</span>
                  <span className="intro__summary num">{preview.summary}</span>
                </span>
              </button>
            </li>
          ))}
        </ol>
      ) : (
        <Mark className="intro__mark" />
      )}
    </div>
  );
}

export function MetricsSlide({ metrics }: { metrics: TrainingReport | null }) {
  const rows = metrics ? metricRows(metrics) : [];
  return (
    <div className="slide slide--metrics">
      <p className="micro">Resultado</p>
      <h1 id="pres-title" className="slide__title">
        Modelo contra a regra do livro
      </h1>
      {rows.length === 0 ? (
        <p className="slide__lead">As métricas aparecem aqui depois do treino do modelo.</p>
      ) : (
        <table className="metrics">
          <caption className="slide__caption">
            TPK em {formatCount(metrics?.test_encounters ?? 0)} combates que o modelo nunca viu
          </caption>
          <thead>
            <tr>
              <th scope="col">
                <span className="visually-hidden">Medida</span>
              </th>
              <th scope="col">Livro (VD ÷ NEX)</th>
              <th scope="col">Modelo</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <tr key={row.label}>
                <th scope="row">{row.label}</th>
                <td className="num">{row.rulebook}</td>
                <td className="num metrics__model">{row.model}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}
