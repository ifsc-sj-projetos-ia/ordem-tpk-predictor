import type { AgentSheet, Catalog, Problem } from "../api/types";
import { ATTRIBUTES, CLASS_LETTER } from "../shared/labels";
import { sharedNex } from "./encounterState";
import { agentField, messagesAt, messagesUnder } from "./problems";

interface PartyPanelProps {
  catalog: Catalog;
  party: AgentSheet[];
  problems: Problem[];
  onAdd: () => void;
  onEdit: (index: number) => void;
  onRemove: (index: number) => void;
  onPartyNex: (nex: number) => void;
}

export function PartyPanel(props: PartyPanelProps) {
  const { catalog, party, problems } = props;
  const [, maxParty] = catalog.limits.party_size;
  const nex = sharedNex(party);
  const partyMessages = messagesAt(problems, "party");

  return (
    <section className="calc__party block" aria-labelledby="party-h">
      <div className="block__head">
        <p id="party-h" className="micro">
          Grupo
        </p>
        <span className="block__count num">
          {party.length}/{maxParty}
        </span>
      </div>
      <NexChips levels={catalog.nex_levels} current={nex} onPick={props.onPartyNex} />
      {partyMessages.map((message) => (
        <p key={message} className="field-error">
          {message}
        </p>
      ))}
      <ul className="agents">
        {party.map((agent, index) => (
          <AgentCard
            key={`${agent.name}-${index}`}
            agent={agent}
            catalog={catalog}
            messages={messagesUnder(problems, agentField(index))}
            onEdit={() => props.onEdit(index)}
            onRemove={() => props.onRemove(index)}
          />
        ))}
      </ul>
      <button
        type="button"
        className="add-agent"
        onClick={props.onAdd}
        disabled={party.length >= maxParty}
      >
        <span aria-hidden="true">+</span> Adicionar agente
      </button>
    </section>
  );
}

function NexChips({
  levels,
  current,
  onPick,
}: {
  levels: number[];
  current: number | null;
  onPick: (nex: number) => void;
}) {
  return (
    <div className="nex-chips" role="group" aria-label="NEX do grupo">
      <span className="nex-chips__label micro" aria-hidden="true">
        NEX
      </span>
      {levels.map((level) => (
        <button
          key={level}
          type="button"
          className="chip num"
          aria-pressed={current === level}
          aria-label={`NEX ${level}% para todo o grupo`}
          onClick={() => onPick(level)}
        >
          {level}
        </button>
      ))}
    </div>
  );
}

interface AgentCardProps {
  agent: AgentSheet;
  catalog: Catalog;
  messages: string[];
  onEdit: () => void;
  onRemove: () => void;
}

function AgentCard({ agent, catalog, messages, onEdit, onRemove }: AgentCardProps) {
  const cls = catalog.classes.find((c) => c.id === agent.class);
  const weapon = catalog.weapons.find((w) => w.id === agent.weapon);
  return (
    <li className="agent" data-invalid={messages.length > 0 || undefined}>
      <button
        type="button"
        className="agent__open"
        onClick={onEdit}
        aria-label={`Editar ficha de ${agent.name}: ${cls?.label ?? agent.class}, NEX ${agent.nex}, ${weapon?.label ?? agent.weapon}`}
      >
        <span className="agent__letter" aria-hidden="true">
          {CLASS_LETTER[agent.class]}
        </span>
        <span className="agent__head">
          <span className="agent__name">{agent.name}</span>
          <span className="agent__meta">
            {cls?.label ?? agent.class} · {weapon?.label ?? agent.weapon}
          </span>
        </span>
        <span className="agent__nex num">NEX {agent.nex}</span>
        <span className="agent__attrs num">
          {ATTRIBUTES.map((attribute) => (
            <span key={attribute.id} className="attr" title={attribute.label}>
              <span className="attr__k">{attribute.short}</span>
              {agent.attributes[attribute.id]}
            </span>
          ))}
        </span>
      </button>
      <button
        type="button"
        className="agent__remove"
        onClick={onRemove}
        aria-label={`Remover ${agent.name}`}
      >
        <svg viewBox="0 0 12 12" aria-hidden="true">
          <path
            d="M3 3l6 6M9 3l-6 6"
            stroke="currentColor"
            strokeWidth="1.4"
            strokeLinecap="round"
          />
        </svg>
      </button>
      {messages[0] && (
        <p className="field-error agent__error">
          {messages.length > 1 ? `${messages[0]} (+${messages.length - 1})` : messages[0]}
        </p>
      )}
    </li>
  );
}
