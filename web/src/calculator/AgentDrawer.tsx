import { useEffect, useRef } from "react";
import type {
  AgentSheet,
  AttributeId,
  Catalog,
  ClassId,
  GradeId,
  Problem,
  TpkApi,
} from "../api/types";
import { ATTRIBUTES, CLASS_ORDER, GRADE_LEVELS, GRADES } from "../shared/labels";
import { agentField, messagesAt } from "./problems";

interface AgentDrawerProps {
  api: TpkApi;
  catalog: Catalog;
  agent: AgentSheet;
  index: number;
  problems: Problem[];
  onChange: (agent: AgentSheet) => void;
  onClose: () => void;
}

/** Keeps the weapon and protection legal for a new class: the first allowed ones replace them. */
export function withClass(agent: AgentSheet, cls: ClassId, catalog: Catalog): AgentSheet {
  const allowed = catalog.classes.find((c) => c.id === cls);
  if (!allowed) return { ...agent, class: cls };
  const weapon = allowed.weapons.includes(agent.weapon)
    ? agent.weapon
    : (allowed.weapons[0] ?? agent.weapon);
  const protection =
    agent.protection !== null && allowed.protections.includes(agent.protection)
      ? agent.protection
      : null;
  return { ...agent, class: cls, weapon, protection };
}

export function AgentDrawer({
  api,
  catalog,
  agent,
  index,
  problems,
  onChange,
  onClose,
}: AgentDrawerProps) {
  const dialog = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const element = dialog.current;
    if (element && !element.open) element.showModal?.();
  }, []);

  const field = (path: string) => messagesAt(problems, agentField(index, path));
  const cls = catalog.classes.find((c) => c.id === agent.class);
  const weapons = catalog.weapons.filter((w) => cls?.weapons.includes(w.id));
  const protections = catalog.protections.filter((p) => cls?.protections.includes(p.id));
  const setAttribute = (id: AttributeId, value: number) =>
    onChange({ ...agent, attributes: { ...agent.attributes, [id]: value } });
  const setGrade = (id: GradeId, value: number) =>
    onChange({ ...agent, grades: { ...agent.grades, [id]: value } });
  const suggest = async () =>
    onChange({ ...(await api.suggestAgent(agent.class, agent.nex)), name: agent.name });

  return (
    <dialog ref={dialog} className="drawer" aria-labelledby="drawer-h" onClose={onClose}>
      <div className="drawer__head">
        <h2 id="drawer-h" className="drawer__title">
          Ficha de {agent.name}
        </h2>
        <button type="button" className="icon-btn" onClick={onClose} aria-label="Fechar a ficha">
          <svg viewBox="0 0 12 12" aria-hidden="true">
            <path
              d="M3 3l6 6M9 3l-6 6"
              stroke="currentColor"
              strokeWidth="1.4"
              strokeLinecap="round"
            />
          </svg>
        </button>
      </div>

      <div className="drawer__body">
        <div className="field">
          <label htmlFor="agent-name">Nome</label>
          <input
            id="agent-name"
            type="text"
            value={agent.name}
            onChange={(event) => onChange({ ...agent, name: event.target.value })}
          />
        </div>

        <fieldset className="field">
          <legend>Classe</legend>
          <div className="segmented">
            {CLASS_ORDER.map((id) => (
              <button
                key={id}
                type="button"
                aria-pressed={agent.class === id}
                onClick={() => onChange(withClass(agent, id, catalog))}
              >
                {catalog.classes.find((c) => c.id === id)?.label ?? id}
              </button>
            ))}
          </div>
        </fieldset>

        <fieldset className="field">
          <legend>NEX</legend>
          <div className="nex-chips nex-chips--wrap">
            {catalog.nex_levels.map((level) => (
              <button
                key={level}
                type="button"
                className="chip num"
                aria-pressed={agent.nex === level}
                onClick={() => onChange({ ...agent, nex: level })}
              >
                {level}
              </button>
            ))}
          </div>
          <FieldErrors messages={field("nex")} />
        </fieldset>

        <fieldset className="field">
          <legend>Atributos</legend>
          <div className="attr-grid">
            {ATTRIBUTES.map((attribute) => (
              <div
                key={attribute.id}
                className="attr-edit"
                data-invalid={field(`attributes.${attribute.id}`).length > 0 || undefined}
              >
                <span className="attr-edit__label">{attribute.label}</span>
                <span className="stepper">
                  <button
                    type="button"
                    aria-label={`Diminuir ${attribute.label}`}
                    disabled={agent.attributes[attribute.id] <= 0}
                    onClick={() => setAttribute(attribute.id, agent.attributes[attribute.id] - 1)}
                  >
                    −
                  </button>
                  <span className="stepper__value num">{agent.attributes[attribute.id]}</span>
                  <button
                    type="button"
                    aria-label={`Aumentar ${attribute.label}`}
                    disabled={agent.attributes[attribute.id] >= 5}
                    onClick={() => setAttribute(attribute.id, agent.attributes[attribute.id] + 1)}
                  >
                    +
                  </button>
                </span>
                <FieldErrors messages={field(`attributes.${attribute.id}`)} />
              </div>
            ))}
          </div>
          <FieldErrors messages={field("attributes")} />
        </fieldset>

        <fieldset className="field">
          <legend>Perícias</legend>
          <div className="grade-grid">
            {GRADES.map((grade) => (
              <div key={grade.id} className="grade-row">
                <span className="grade-row__label">{grade.label}</span>
                <div className="segmented segmented--small" role="group" aria-label={grade.label}>
                  {GRADE_LEVELS.map((level) => (
                    <button
                      key={level.value}
                      type="button"
                      aria-pressed={agent.grades[grade.id] === level.value}
                      title={level.label}
                      onClick={() => setGrade(grade.id, level.value)}
                    >
                      {level.label}
                    </button>
                  ))}
                </div>
                <FieldErrors messages={field(`grades.${grade.id}`)} />
              </div>
            ))}
          </div>
        </fieldset>

        <div className="field">
          <label htmlFor="agent-weapon">Arma</label>
          <select
            id="agent-weapon"
            value={agent.weapon}
            onChange={(event) => onChange({ ...agent, weapon: event.target.value })}
          >
            {weapons.map((weapon) => (
              <option key={weapon.id} value={weapon.id}>
                {weapon.label} · {weapon.damage} · {weapon.critical}
              </option>
            ))}
          </select>
          <FieldErrors messages={field("weapon")} />
        </div>

        <div className="field">
          <label htmlFor="agent-protection">Proteção</label>
          <select
            id="agent-protection"
            value={agent.protection ?? ""}
            onChange={(event) => onChange({ ...agent, protection: event.target.value || null })}
          >
            <option value="">Nenhuma</option>
            {protections.map((protection) => (
              <option key={protection.id} value={protection.id}>
                {protection.label} · Defesa +{protection.defense}
              </option>
            ))}
          </select>
          <FieldErrors messages={field("protection")} />
        </div>
      </div>

      <div className="drawer__foot">
        <button type="button" className="btn btn--secondary" onClick={suggest}>
          Usar ficha sugerida
        </button>
      </div>
    </dialog>
  );
}

function FieldErrors({ messages }: { messages: string[] }) {
  if (!messages.length) return null;
  return (
    <>
      {messages.map((message) => (
        <p key={message} className="field-error">
          {message}
        </p>
      ))}
    </>
  );
}
