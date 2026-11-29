import type { ReactNode } from "react";
import type { Catalog, Prediction, PresentationEncounter } from "../api/types";
import { ElementDot } from "../calculator/ThreatPanel";
import { formatCount, formatElapsed, formatInterval, formatPercent } from "../shared/format";
import { CLASS_LETTER } from "../shared/labels";
import { verdictFor } from "../shared/risk";
import type { SimulationSlot } from "./PresentationPage";
import { ROLE_LIMITATIONS, ROLE_TITLES } from "./script";
import { isRevealed, type Phase, type Step } from "./steps";

interface EncounterSlideProps {
  catalog: Catalog;
  step: Step;
  number: number;
  total: number;
  encounter: PresentationEncounter;
  prediction?: Prediction;
  simulation?: SimulationSlot;
}

export function EncounterSlide(props: EncounterSlideProps) {
  const { catalog, step, encounter, prediction, simulation } = props;
  const shown = (phase: Phase) => isRevealed(step, phase);
  return (
    <div className="slide slide--encounter">
      <div className="slide__head">
        <h1 id="pres-title" className="slide__title">
          {encounter.label ?? ROLE_TITLES[encounter.role]}
        </h1>
        <Lineup catalog={catalog} encounter={encounter} />
      </div>
      <div className="verdicts">
        <Reveal shown={shown("book")} className="verdict">
          <p className="micro">O livro diz</p>
          <p className="verdict__word">{prediction?.book?.label ?? "—"}</p>
          {prediction?.book && (
            <p className="verdict__sub num">
              VD {prediction.book.vd_sum} / NEX {prediction.book.nex_sum}
            </p>
          )}
        </Reveal>
        <Reveal shown={shown("model")} className="verdict">
          <p className="micro">O modelo estima</p>
          <BigProbability value={prediction?.model?.p_tpk?.value} />
          <p className="verdict__sub">na hora, sem simular</p>
        </Reveal>
        <Reveal shown={shown("simulator")} className="verdict">
          <p className="micro">O simulador confirma</p>
          <SimulatorResult slot={simulation} />
        </Reveal>
      </div>
      <div className="slide__foot">
        <Reveal shown={shown("why")} className="why">
          <p className="micro">Por quê</p>
          <ul>
            {(prediction?.model?.factors ?? []).slice(0, 3).map((factor) => (
              <li key={factor.text} data-direction={factor.direction}>
                <span aria-hidden="true">{factor.direction === "up" ? "↑" : "↓"}</span>{" "}
                {factor.text}
              </li>
            ))}
          </ul>
        </Reveal>
        <Reveal shown={shown("limitation")} className="limitation">
          <p className="micro">Limite</p>
          <p>{ROLE_LIMITATIONS[encounter.role]}</p>
        </Reveal>
      </div>
    </div>
  );
}

function Reveal({
  shown,
  className,
  children,
}: {
  shown: boolean;
  className: string;
  children: ReactNode;
}) {
  return (
    <div className={`reveal ${className}`} data-shown={shown} aria-hidden={!shown}>
      {children}
    </div>
  );
}

function BigProbability({ value }: { value?: number }) {
  if (value === undefined) return <p className="verdict__big num">—</p>;
  const verdict = verdictFor(value);
  return (
    <p className="verdict__big num" data-verdict={verdict.id}>
      {formatPercent(value)} <span className="verdict__label">{verdict.label}</span>
    </p>
  );
}

function SimulatorResult({ slot }: { slot?: SimulationSlot }) {
  if (!slot || slot.status === "running")
    return (
      <>
        <p className="verdict__big num verdict__big--wait">…</p>
        <p className="verdict__sub">Simulando {formatCount(1000)} combates</p>
      </>
    );
  if (slot.status === "error")
    return (
      <>
        <p className="verdict__big num">—</p>
        <p className="verdict__sub">A simulação falhou</p>
      </>
    );
  const { p_tpk: p, n, elapsed_ms: elapsed } = slot.simulation;
  return (
    <>
      <BigProbability value={p.value} />
      <p className="verdict__sub num">
        {p.low !== undefined && p.high !== undefined ? `${formatInterval(p.low, p.high)} · ` : ""}
        {formatElapsed(elapsed)}
      </p>
      <p className="visually-hidden">{formatCount(n)} combates simulados</p>
    </>
  );
}

function Lineup({ catalog, encounter }: { catalog: Catalog; encounter: PresentationEncounter }) {
  return (
    <div className="lineup">
      <ul className="lineup__party" aria-label="Grupo">
        {nexGroups(encounter).map(([nex, agents]) => (
          <li key={nex} className="lineup__agent">
            {agents.map((agent, i) => (
              <span key={`${agent.name}-${i}`} className="agent__letter" title={agent.name}>
                {CLASS_LETTER[agent.class]}
                <span className="visually-hidden">
                  {catalog.classes.find((c) => c.id === agent.class)?.label}
                </span>
              </span>
            ))}
            <span className="num">NEX {nex}</span>
          </li>
        ))}
      </ul>
      <span className="lineup__versus micro">contra</span>
      <ul className="lineup__threats" aria-label="Ameaças">
        {encounter.threats.map((pick) => {
          const threat = catalog.threats.find((t) => t.id === pick.id);
          return (
            <li key={pick.id} className="lineup__threat">
              <ElementDot element={threat?.element} />
              <span className="num">{pick.count}×</span> {threat?.label ?? pick.id}
            </li>
          );
        })}
      </ul>
    </div>
  );
}

/** Agents grouped by NEX, so a party at one NEX reads as one chip: [C][E][O] NEX 25. */
function nexGroups(
  encounter: PresentationEncounter,
): Array<[number, PresentationEncounter["party"]]> {
  const groups = new Map<number, PresentationEncounter["party"]>();
  for (const agent of encounter.party)
    groups.set(agent.nex, [...(groups.get(agent.nex) ?? []), agent]);
  return [...groups.entries()];
}
