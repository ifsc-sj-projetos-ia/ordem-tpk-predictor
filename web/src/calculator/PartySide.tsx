import { Pencil, Plus, Undo2, X } from "lucide-react";
import type { AgentSheet, Catalog, Problem } from "../api/types";
import { cn } from "../shared/cn";
import { AgentPortrait } from "../shared/Portrait";
import { ColumnHead, FieldErrors, micro } from "../shared/ui";
import { sharedNex } from "./encounterState";
import { PlayLevel } from "./PlayLevel";
import { agentField, messagesAt, messagesUnder } from "./problems";

interface PartySideProps {
  catalog: Catalog;
  party: AgentSheet[];
  current: number;
  problems: Problem[];
  onPick: (index: number) => void;
  onAdd: () => void;
  onEdit: (index: number) => void;
  onRemove: (index: number) => void;
  /** Brings back the agent removed last; absent when there is nothing to undo. */
  onUndo?: () => void;
  onPartyNex: (nex: number) => void;
  /** The agents' play level (party_tactics), set beside the NEX: both describe the party. */
  tactics: number;
  onTactics: (tactics: number) => void;
}

const overlayButton =
  "absolute top-2 grid size-9 max-lg:size-11 cursor-pointer place-items-center bg-black/60 text-[#e9e2d2] opacity-80 transition-[opacity,background-color] duration-150 hover:opacity-100";

/** The party: the chosen agent big, the rest as small portraits to switch to, the NEX and how
 * well the agents play. */
export function PartySide(props: PartySideProps) {
  const { catalog, party, current, problems } = props;
  const agent = party[current];
  const [, maxParty] = catalog.limits.party_size;
  const full = party.length >= maxParty;
  const className = (sheet: AgentSheet) =>
    catalog.classes.find((c) => c.id === sheet.class)?.label ?? sheet.class;

  return (
    <section aria-labelledby="party-h" className="@container grid content-start gap-3">
      <ColumnHead
        id="party-h"
        title="Grupo"
        aside={`${party.length}/${maxParty}`}
        action={
          props.onUndo && (
            <button
              type="button"
              className="inline-grid size-6 cursor-pointer place-items-center text-muted transition-colors duration-150 hover:text-ink max-lg:size-11"
              onClick={props.onUndo}
              aria-label="Desfazer"
              title="Desfazer"
            >
              <Undo2 className="size-4" aria-hidden="true" />
            </button>
          )
        }
      />
      {agent ? (
        <div
          key={`${agent.name}-${current}`}
          className="group relative animate-step-in motion-reduce:animate-none max-lg:max-w-56"
        >
          <button
            type="button"
            className="relative block aspect-[4/5] w-full cursor-pointer overflow-hidden border border-hairline p-0 text-left transition-[border-color] duration-150 hover:border-danger lg:max-h-[calc(100dvh-550px)]"
            onClick={() => props.onEdit(current)}
            aria-label={`Editar ficha de ${agent.name}: ${className(agent)}, NEX ${agent.nex}`}
          >
            <AgentPortrait
              cls={agent.class}
              portrait={agent.portrait}
              className="scratched absolute inset-0 size-full"
            />
            <span className="absolute inset-x-0 bottom-0 grid gap-1 p-3 text-[#e9e2d2]">
              <span className="font-display text-[clamp(22px,12cqi,36px)] leading-[0.95] font-semibold text-balance">
                {agent.name}
              </span>
              <span className="text-small text-[#ebe1d1]/80">
                {className(agent)} · NEX {agent.nex}%
              </span>
            </span>
          </button>
          <span className={cn(overlayButton, "pointer-events-none left-2")} aria-hidden="true">
            <Pencil className="size-4" />
          </span>
          <button
            type="button"
            className={cn(overlayButton, "right-2 hover:bg-accent")}
            onClick={() => props.onRemove(current)}
            aria-label={`Remover ${agent.name}`}
            title={`Remover ${agent.name}`}
          >
            <X className="size-4" aria-hidden="true" />
          </button>
        </div>
      ) : (
        <p className="border border-dashed border-line-strong px-3 py-4 text-small text-muted">
          Grupo vazio.
        </p>
      )}
      <FieldErrors messages={agent ? messagesUnder(problems, agentField(current)) : []} />
      <ul className="grid grid-cols-5 gap-1.5 max-lg:max-w-80" aria-label="Agentes do grupo">
        {party.map((sheet, index) => (
          <li key={`${sheet.name}-${index}`}>
            <button
              type="button"
              className={cn(
                "relative block aspect-square w-full cursor-pointer overflow-hidden border p-0 transition-[border-color,transform] duration-150 hover:border-danger active:translate-y-px",
                index === current
                  ? "border-danger shadow-[0_0_0_1px_var(--danger-text)]"
                  : "border-hairline",
              )}
              onClick={() => props.onPick(index)}
              aria-label={`Escolher ${sheet.name}`}
              aria-pressed={index === current}
              title={sheet.name}
            >
              <AgentPortrait cls={sheet.class} portrait={sheet.portrait} className="size-full" />
              {messagesUnder(problems, agentField(index)).length > 0 && (
                <span
                  className="absolute top-1 right-1 size-2 rotate-45 bg-danger"
                  aria-hidden="true"
                />
              )}
            </button>
          </li>
        ))}
        {!full && (
          <li>
            <button
              type="button"
              className="grid aspect-square w-full cursor-pointer place-items-center border border-dashed border-line-strong text-muted transition-colors duration-150 hover:border-danger hover:text-ink"
              onClick={props.onAdd}
              aria-label="Adicionar agente"
              title="Adicionar agente"
            >
              <Plus className="size-5" aria-hidden="true" />
            </button>
          </li>
        )}
      </ul>
      {/* wraps rather than overflow when the column is at its narrowest */}
      <div className="flex flex-wrap items-center justify-between gap-x-3 gap-y-2 max-lg:max-w-80">
        <label className="flex items-center gap-2">
          <span className={micro}>NEX</span>
          <select
            value={sharedNex(party) ?? ""}
            onChange={(event) => props.onPartyNex(Number(event.target.value))}
            aria-label="NEX do grupo"
            className="figure h-9 cursor-pointer border-0 border-b border-line-strong bg-transparent px-1 text-body text-ink transition-colors duration-150 hover:border-danger max-lg:h-11"
          >
            {sharedNex(party) === null && <option value="">misto</option>}
            {catalog.nex_levels.map((level) => (
              <option key={level} value={level}>
                {level}%
              </option>
            ))}
          </select>
        </label>
        <PlayLevel tactics={props.tactics} onChange={props.onTactics} />
      </div>
      <FieldErrors messages={messagesAt(problems, "party")} />
    </section>
  );
}
