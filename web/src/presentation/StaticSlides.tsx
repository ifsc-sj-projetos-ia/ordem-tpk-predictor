import type { Scoreboard } from "../api/types";
import { cn } from "../shared/cn";
import { formatCount } from "../shared/format";
import { Mark } from "../shared/Mark";
import { micro } from "../shared/ui";

export interface EncounterPreview {
  title: string;
  summary: string;
}

interface IntroSlideProps {
  status?: string;
  previews?: EncounterPreview[];
  onJump?: (encounter: number) => void;
}

const label = cn(micro, "text-pres-small");

export function IntroSlide({ status, previews = [], onJump }: IntroSlideProps) {
  return (
    <div className="grid items-center gap-[var(--gutter)] lg:grid-cols-[minmax(0,7fr)_minmax(0,5fr)]">
      <div className="flex flex-col gap-6">
        <p className={label}>Ordem Paranormal · 1ª edição</p>
        <h1
          id="pres-title"
          className="max-w-[16ch] font-display text-[48px] leading-[1] font-black tracking-[-0.02em] uppercase lg:text-[max(64px,10vh)]"
        >
          Risco de TPK em três combates
        </h1>
        <p className="max-w-[36ch] text-pres leading-[1.35]">
          O que o livro diz, o que o modelo estima e o que {formatCount(1000)} simulações confirmam.
        </p>
        {status && (
          <p className="text-pres text-muted" role="status">
            {status}
          </p>
        )}
      </div>
      {previews.length > 0 ? (
        <ol className="grid gap-3" aria-label="Combates">
          {previews.map((preview, i) => (
            <li key={preview.title}>
              <button
                type="button"
                className="flex w-full cursor-pointer items-center gap-4 rounded-md border border-hairline bg-panel p-6 text-left text-ink transition-[transform,border-color] duration-120 ease-kit pointer-fine:hover:-translate-y-0.5 pointer-fine:hover:border-line-strong pointer-fine:hover:duration-180"
                onClick={() => onJump?.(i)}
              >
                <span className="grid size-[1.6em] flex-none place-items-center rounded-sm border border-accent font-mono text-pres text-danger">
                  {i + 1}
                </span>
                <span className="grid gap-1">
                  <span className="font-display text-pres leading-tight font-medium">
                    {preview.title}
                  </span>
                  <span className="font-mono text-[max(18px,2vh)] text-muted">
                    {preview.summary}
                  </span>
                </span>
              </button>
            </li>
          ))}
        </ol>
      ) : (
        <Mark className="w-[min(100%,40vh)] justify-self-center text-accent opacity-60" />
      )}
    </div>
  );
}

/** The model against the rulebook, as the server words and formats it (GET /api/presentation). */
export function ScoreboardSlide({ scoreboard }: { scoreboard?: Scoreboard }) {
  return (
    <div className="flex flex-col gap-4">
      <p className={label}>Resultado</p>
      <h1
        id="pres-title"
        className="font-display text-[max(40px,5.4vh)] leading-[1.02] font-black tracking-[-0.02em] uppercase"
      >
        Modelo contra a regra do livro
      </h1>
      {scoreboard ? (
        <table className="w-full border-collapse text-pres">
          <caption className="caption-bottom pt-6 text-left text-pres text-muted">
            {scoreboard.caption}
          </caption>
          <thead>
            <tr className="text-[max(18px,2vh)] text-muted">
              {scoreboard.columns.map((column) => (
                <th key={column} scope="col" className={cn(cell, "font-normal")}>
                  {column}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {scoreboard.rows.map(([measure, ...values]) => (
              <tr key={measure}>
                <th scope="row" className={cn(cell, "font-normal")}>
                  {measure}
                </th>
                {values.map((value, i) => (
                  <td
                    key={i}
                    className={cn(cell, number, i === values.length - 1 && "text-danger")}
                  >
                    {value}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      ) : (
        <p className="text-pres">As métricas aparecem aqui depois do treino do modelo.</p>
      )}
    </div>
  );
}

const cell = "border-b border-hairline px-3 py-4 text-left";
const number = "font-mono text-[28px] whitespace-nowrap lg:text-[max(40px,5vh)]";
