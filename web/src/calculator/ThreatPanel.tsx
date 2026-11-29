import { useMemo, useState } from "react";
import type { Catalog, CatalogThreat, Problem, ThreatPick } from "../api/types";
import { ELEMENT_LABELS } from "../shared/labels";
import { threatTotal } from "./encounterState";
import { messagesUnder } from "./problems";

interface ThreatPanelProps {
  catalog: Catalog;
  threats: ThreatPick[];
  problems: Problem[];
  onCount: (id: string, count: number) => void;
}

/** Lowercase without accents, so "zumbi sangue" finds "Zumbi de Sangue" and "vd 40" finds VD 40. */
export function searchKey(text: string): string {
  return text.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();
}

export function matchesThreat(threat: CatalogThreat, query: string): boolean {
  const words = searchKey(query).split(/\s+/).filter(Boolean);
  const haystack = searchKey(
    `${threat.label} vd ${threat.challenge_value} ${ELEMENT_LABELS[threat.element ?? ""] ?? ""}`,
  );
  return words.every((word) => haystack.includes(word));
}

export function ThreatPanel({ catalog, threats, problems, onCount }: ThreatPanelProps) {
  const [query, setQuery] = useState("");
  const total = threatTotal(threats);
  const max = catalog.limits.max_threats;
  const counts = useMemo(() => new Map(threats.map((pick) => [pick.id, pick.count])), [threats]);
  const visible = catalog.threats.filter((threat) => matchesThreat(threat, query));
  const messages = messagesUnder(problems, "threats");

  return (
    <section className="calc__threats block" aria-labelledby="threats-h">
      <div className="block__head">
        <h2 id="threats-h" className="micro">
          Ameaças
        </h2>
        <span className="block__count num">
          {total}/{max}
        </span>
      </div>
      <ul className="picked" aria-label="Ameaças escolhidas">
        {threats.map((pick) => {
          const threat = catalog.threats.find((t) => t.id === pick.id);
          return (
            <li key={pick.id}>
              <button
                type="button"
                className="picked__chip"
                onClick={() => onCount(pick.id, 0)}
                aria-label={`Tirar ${threat?.label ?? pick.id}`}
              >
                <ElementDot element={threat?.element} />
                <span className="num">{pick.count}×</span> {threat?.label ?? pick.id}
                <svg viewBox="0 0 12 12" aria-hidden="true">
                  <path
                    d="M3 3l6 6M9 3l-6 6"
                    stroke="currentColor"
                    strokeWidth="1.4"
                    strokeLinecap="round"
                  />
                </svg>
              </button>
            </li>
          );
        })}
      </ul>
      {messages.map((message) => (
        <p key={message} className="field-error">
          {message}
        </p>
      ))}
      <label className="search">
        <span className="visually-hidden">Buscar ameaça</span>
        <svg viewBox="0 0 16 16" aria-hidden="true">
          <circle cx="7" cy="7" r="4.5" fill="none" stroke="currentColor" strokeWidth="1.4" />
          <path
            d="M10.5 10.5 14 14"
            stroke="currentColor"
            strokeWidth="1.4"
            strokeLinecap="round"
          />
        </svg>
        <input
          type="search"
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          placeholder="Buscar por nome, VD ou elemento"
          autoComplete="off"
        />
      </label>
      <ul className="threats" aria-label="Catálogo de ameaças">
        {visible.map((threat) => (
          <ThreatRow
            key={threat.id}
            threat={threat}
            count={counts.get(threat.id) ?? 0}
            full={total >= max}
            onCount={(count) => onCount(threat.id, count)}
          />
        ))}
        {visible.length === 0 && <li className="threats__empty">Nenhuma ameaça com esse nome.</li>}
      </ul>
    </section>
  );
}

function ThreatRow({
  threat,
  count,
  full,
  onCount,
}: {
  threat: CatalogThreat;
  count: number;
  full: boolean;
  onCount: (count: number) => void;
}) {
  return (
    <li className="threat" data-picked={count > 0 || undefined}>
      <ElementDot element={threat.element} />
      <span className="threat__name">{threat.label}</span>
      <span className="threat__vd num">VD {threat.challenge_value}</span>
      <span className="stepper">
        <button
          type="button"
          onClick={() => onCount(count - 1)}
          disabled={count === 0}
          aria-label={`Menos uma ${threat.label}`}
        >
          −
        </button>
        <span className="stepper__value num" aria-live="polite">
          {count}
        </span>
        <button
          type="button"
          onClick={() => onCount(count + 1)}
          disabled={full}
          aria-label={`Mais uma ${threat.label}`}
        >
          +
        </button>
      </span>
    </li>
  );
}

export function ElementDot({ element }: { element?: string | null }) {
  if (!element) return <span className="dot dot--none" aria-hidden="true" />;
  return (
    <span
      className={`dot dot--${element}`}
      role="img"
      aria-label={ELEMENT_LABELS[element] ?? element}
      title={ELEMENT_LABELS[element] ?? element}
    />
  );
}
