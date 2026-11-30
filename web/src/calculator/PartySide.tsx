import { Pencil, Plus, X } from "lucide-react";
import type { AgentSheet, Catalog, Problem } from "../api/types";
import { cn } from "../shared/cn";
import { AgentPortrait } from "../shared/Portrait";
import { FieldErrors, micro } from "../shared/ui";
import { sharedNex } from "./encounterState";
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
  onPartyNex: (nex: number) => void;
}

/** Player 1: the chosen agent big, the rest of the party as small portraits to switch to. */
export function PartySide(props: PartySideProps) {
  const { catalog, party, current, problems } = props;
  const agent = party[current];
  const full = party.length >= catalog.limits.party_size[1];
  const className = (sheet: AgentSheet) =>
    catalog.classes.find((c) => c.id === sheet.class)?.label ?? sheet.class;

  return (
    <section aria-label="Grupo" className="@container flex min-h-0 flex-col gap-3">
      {agent ? (
        <div
          key={`${agent.name}-${current}`}
          className="animate-step-in motion-reduce:animate-none"
        >
          <div className="group relative w-full max-lg:w-40 lg:max-w-[var(--hero-portrait)]">
            <button
              type="button"
              className="relative block w-full cursor-pointer border border-hairline p-0 transition-[border-color] duration-150 hover:border-danger"
              onClick={() => props.onEdit(current)}
              aria-label={`Editar ficha de ${agent.name}: ${className(agent)}, NEX ${agent.nex}`}
            >
              <AgentPortrait
                cls={agent.class}
                portrait={agent.portrait}
                className="scratched aspect-[4/5] w-full"
              />
              <span className="absolute top-2 left-2 grid size-9 place-items-center bg-black/60 text-[#e9e2d2] opacity-70 transition-opacity group-hover:opacity-100">
                <Pencil className="size-4" aria-hidden="true" />
              </span>
            </button>
            <button
              type="button"
              className="absolute top-2 right-2 grid size-9 cursor-pointer place-items-center bg-black/60 text-[#e9e2d2] opacity-70 transition-[opacity,background-color] hover:bg-accent hover:opacity-100"
              onClick={() => props.onRemove(current)}
              aria-label={`Remover ${agent.name}`}
            >
              <X className="size-4" aria-hidden="true" />
            </button>
          </div>
          <p className="mt-3 font-display text-[clamp(22px,13cqi,52px)] break-normal [overflow-wrap:normal] leading-[0.95] font-black tracking-[-0.02em] uppercase">
            {agent.name}
          </p>
          <p className="mt-1 font-mono text-small text-ink/75">
            {className(agent)} · NEX {agent.nex}%
          </p>
          <FieldErrors messages={messagesUnder(problems, agentField(current))} />
        </div>
      ) : (
        <p className="text-muted">Grupo vazio.</p>
      )}
      <ul className="flex flex-wrap gap-1" aria-label="Agentes do grupo">
        {party.map((sheet, index) => (
          <li key={`${sheet.name}-${index}`}>
            <button
              type="button"
              className={cn(
                "relative block size-12 cursor-pointer border p-0 transition-[border-color,transform] duration-150 hover:border-danger active:translate-y-px",
                index === current
                  ? "border-danger shadow-[0_0_0_1px_var(--danger-text)]"
                  : "border-hairline",
              )}
              onClick={() => props.onPick(index)}
              aria-label={`Escolher ${sheet.name}`}
              aria-pressed={index === current}
            >
              <AgentPortrait cls={sheet.class} portrait={sheet.portrait} />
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
              className="grid size-12 cursor-pointer place-items-center border border-dashed border-line-strong text-muted transition-colors hover:border-danger hover:text-ink"
              onClick={props.onAdd}
              aria-label="Adicionar agente"
            >
              <Plus className="size-5" aria-hidden="true" />
            </button>
          </li>
        )}
      </ul>
      <label className="flex items-center gap-2">
        <span className={cn(micro, "text-ink/75")}>NEX do grupo</span>
        <select
          value={sharedNex(party) ?? ""}
          onChange={(event) => props.onPartyNex(Number(event.target.value))}
          className="h-9 cursor-pointer border border-line-strong bg-bg px-2 font-mono text-small text-ink hover:border-danger"
        >
          {sharedNex(party) === null && <option value="">misto</option>}
          {catalog.nex_levels.map((level) => (
            <option key={level} value={level}>
              {level}%
            </option>
          ))}
        </select>
      </label>
      <FieldErrors messages={messagesAt(problems, "party")} />
    </section>
  );
}
