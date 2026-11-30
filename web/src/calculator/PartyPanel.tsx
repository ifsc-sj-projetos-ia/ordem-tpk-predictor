import { Plus, X } from "lucide-react";
import type { AgentSheet, Catalog, Problem } from "../api/types";
import { cn } from "../shared/cn";
import { ATTRIBUTES, CLASS_LETTER } from "../shared/labels";
import { ClassLetter, FieldErrors, micro, NexChips, Panel, PanelHead } from "../shared/ui";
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

  return (
    <Panel aria-labelledby="party-h" className="sm:col-[1/span_6] sm:row-start-2 xl:col-[1/span_4]">
      <PanelHead
        id="party-h"
        label="Grupo"
        aside={
          <span className="font-mono text-label text-muted">
            {party.length}/{maxParty}
          </span>
        }
      />
      <div className="flex flex-wrap items-center gap-1">
        <span className={cn(micro, "mr-2")} aria-hidden="true">
          NEX
        </span>
        <NexChips
          levels={catalog.nex_levels}
          current={sharedNex(party)}
          onPick={props.onPartyNex}
          label="NEX de todo o grupo"
          className="contents"
        />
      </div>
      <FieldErrors messages={messagesAt(problems, "party")} />
      <ul className="agents -mx-1 grid min-h-0 gap-2 overflow-y-auto p-1 max-xl:overflow-visible">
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
        className="flex h-[var(--btn-h)] flex-none cursor-pointer items-center justify-center gap-2 rounded-sm border border-dashed border-line-strong bg-transparent text-small font-medium text-ink transition-colors duration-150 hover:enabled:border-ink hover:enabled:bg-ink/5 active:enabled:translate-y-px active:enabled:scale-[.985] disabled:cursor-default disabled:text-muted"
        onClick={props.onAdd}
        disabled={party.length >= maxParty}
      >
        <Plus className="size-4" aria-hidden="true" /> Adicionar agente
      </button>
    </Panel>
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
  const cls = catalog.classes.find((c) => c.id === agent.class)?.label ?? agent.class;
  const weapon = catalog.weapons.find((w) => w.id === agent.weapon)?.label ?? agent.weapon;
  return (
    // An agent row lifts 2px under the pointer, like the kit's linked cards (motion.md).
    <li
      className={cn(
        "relative grid grid-cols-[minmax(0,1fr)_auto] rounded-sm border bg-bg transition-[transform,border-color] duration-120 ease-kit pointer-fine:hover:-translate-y-0.5 pointer-fine:hover:border-line-strong pointer-fine:hover:duration-180",
        messages.length ? "border-danger/70" : "border-hairline",
      )}
    >
      <button
        type="button"
        className="grid cursor-pointer grid-cols-[auto_minmax(0,1fr)_auto] items-center gap-x-3 gap-y-2 rounded-sm bg-transparent p-3 text-left text-ink [grid-template-areas:'letter_head_nex'_'letter_attrs_attrs']"
        onClick={onEdit}
        aria-label={`Editar ficha de ${agent.name}: ${cls}, NEX ${agent.nex}, ${weapon}`}
      >
        <ClassLetter letter={CLASS_LETTER[agent.class]} className="self-start [grid-area:letter]" />
        <span className="grid min-w-0 [grid-area:head]">
          <span className="truncate font-medium">{agent.name}</span>
          <span className="truncate text-small text-muted">
            {cls} · {weapon}
          </span>
        </span>
        <span className="rounded-sm border border-line-strong px-2 py-0.5 font-mono text-label [grid-area:nex]">
          NEX {agent.nex}
        </span>
        <span className="flex flex-wrap gap-x-3 gap-y-1 font-mono text-small [grid-area:attrs]">
          {ATTRIBUTES.map((attribute) => (
            <span key={attribute.id} title={attribute.label}>
              <span className="mr-[3px] text-label text-muted">{attribute.short}</span>
              {agent.attributes[attribute.id]}
            </span>
          ))}
        </span>
      </button>
      <button
        type="button"
        className="mt-2 mr-2 grid size-8 cursor-pointer place-items-center self-start rounded-sm bg-transparent text-muted transition-colors duration-150 hover:bg-ink/10 hover:text-ink max-sm:m-0 max-sm:size-11"
        onClick={onRemove}
        aria-label={`Remover ${agent.name}`}
      >
        <X className="size-3.5" aria-hidden="true" />
      </button>
      {messages[0] && (
        <p className="col-span-full px-3 pb-3 pl-14 text-small leading-snug text-danger">
          {messages.length > 1 ? `${messages[0]} (+${messages.length - 1})` : messages[0]}
        </p>
      )}
    </li>
  );
}
