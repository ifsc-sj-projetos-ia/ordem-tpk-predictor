import * as Dialog from "@radix-ui/react-dialog";
import { UserRound, X } from "lucide-react";
import { useId, type ReactNode } from "react";
import type { AgentSheet, Catalog, ClassId, GradeId, Problem, TpkApi } from "../api/types";
import { agentField, messagesAt } from "../calculator/problems";
import { cn } from "../shared/cn";
import { CLASS_ORDER, GRADE_LEVELS, GRADES } from "../shared/labels";
import { iconButton } from "../shared/ThemeToggle";
import { FieldErrors, Hint, micro } from "../shared/ui";
import { AttributePentagram } from "./AttributePentagram";
import { withClass, withList, withProtection } from "./sheetEdits";
import { ModificationChips, PowerChips } from "./SheetPicks";
import { attributeProblems } from "./sheetProblems";
import { sheetStats } from "./sheetStats";

export interface SheetEditorProps {
  api: TpkApi;
  catalog: Catalog;
  agent: AgentSheet;
  /** Position in the party: server problems are addressed as `party[index].<field>`. */
  index: number;
  problems: Problem[];
  onChange: (agent: AgentSheet) => void;
  open: boolean;
  onOpenChange: (open: boolean) => void;
}

/** An optional picture URL; the API sheet does not carry one yet, so it is read loosely. */
type WithPortrait = AgentSheet & { portrait?: string };

const underline =
  "h-10 w-full min-w-0 rounded-none border-0 border-b border-line-strong bg-transparent px-0 text-body font-semibold text-ink transition-colors duration-150 focus:border-accent aria-[invalid=true]:border-danger";

/** The Ordem-style agent sheet in a large dialog: portrait, attribute pentagram, pools, gear. */
export function SheetEditor(props: SheetEditorProps) {
  const { api, catalog, agent, index, problems, onChange, open, onOpenChange } = props;
  const field = (path: string) => messagesAt(problems, agentField(index, path));
  const cls = catalog.classes.find((c) => c.id === agent.class);
  const weapons = catalog.weapons.filter((w) => cls?.weapons.includes(w.id));
  const protections = catalog.protections.filter((p) => cls?.protections.includes(p.id));
  const attributes = attributeProblems(problems, index);
  const stats = sheetStats(agent, catalog);
  const trailFrom = catalog.limits.trail_from_nex;
  const trailLocked = agent.nex < trailFrom && !agent.trail;
  const setGrade = (id: GradeId, value: number) =>
    onChange({ ...agent, grades: { ...agent.grades, [id]: value } });
  const suggest = async () =>
    onChange({ ...(await api.suggestAgent(agent.class, agent.nex)), name: agent.name });

  return (
    <Dialog.Root open={open} onOpenChange={onOpenChange}>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-[60] bg-black/70" />
        <Dialog.Content
          className="fixed top-1/2 left-1/2 z-[61] grid max-h-[calc(100dvh-16px)] w-[min(1000px,calc(100vw-16px))] -translate-x-1/2 -translate-y-1/2 grid-rows-[auto_minmax(0,1fr)_auto] rounded-md border border-hairline bg-bg text-ink shadow-2xl"
          aria-describedby={undefined}
        >
          <header className="flex items-start gap-4 border-b border-hairline p-4 sm:p-6">
            <Portrait agent={agent} />
            <div className="grid min-w-0 flex-1 gap-x-6 gap-y-2 sm:grid-cols-[2fr_1fr_auto]">
              <Dialog.Title className="sr-only">Ficha de {agent.name}</Dialog.Title>
              <Underlined label="Agente" errors={[]}>
                {(id) => (
                  <input
                    id={id}
                    type="text"
                    value={agent.name}
                    onChange={(event) => onChange({ ...agent, name: event.target.value })}
                    className={cn(underline, "font-display text-h3")}
                  />
                )}
              </Underlined>
              <Underlined label="Classe" errors={field("class")}>
                {(id, invalid) => (
                  <select
                    id={id}
                    value={agent.class}
                    aria-invalid={invalid}
                    onChange={(event) =>
                      onChange(withClass(agent, event.target.value as ClassId, catalog))
                    }
                    className={underline}
                  >
                    {CLASS_ORDER.map((id) => (
                      <option key={id} value={id}>
                        {catalog.classes.find((c) => c.id === id)?.label ?? id}
                      </option>
                    ))}
                  </select>
                )}
              </Underlined>
              <Underlined label="NEX" errors={field("nex")}>
                {(id, invalid) => (
                  <select
                    id={id}
                    value={agent.nex}
                    aria-invalid={invalid}
                    onChange={(event) => onChange({ ...agent, nex: Number(event.target.value) })}
                    className={cn(underline, "figure text-card")}
                  >
                    {catalog.nex_levels.map((nex) => (
                      <option key={nex} value={nex}>
                        {nex}%
                      </option>
                    ))}
                  </select>
                )}
              </Underlined>
            </div>
            <Dialog.Close className={iconButton} aria-label="Fechar a ficha">
              <X className="size-[18px]" aria-hidden="true" />
            </Dialog.Close>
          </header>

          <div className="grid content-start gap-8 overflow-y-auto p-4 sm:p-6 md:grid-cols-2">
            <div className="grid content-start gap-2">
              <AttributePentagram
                values={agent.attributes}
                onChange={(id, value) =>
                  onChange({ ...agent, attributes: { ...agent.attributes, [id]: value } })
                }
                problems={attributes.byAttribute}
              />
              <FieldErrors messages={attributes.general} />
              <div className="mt-4 grid gap-4">
                <Underlined label="Trilha" errors={field("trail")}>
                  {(id, invalid) => (
                    <select
                      id={id}
                      value={agent.trail ?? ""}
                      aria-invalid={invalid}
                      disabled={trailLocked}
                      onChange={(event) =>
                        onChange(withList(agent, "trail", event.target.value || undefined))
                      }
                      className={cn(underline, "disabled:text-muted")}
                    >
                      <option value="">{trailLocked ? `NEX ${trailFrom}%+` : "Nenhuma"}</option>
                      {cls?.trails.map((trail) => (
                        <option key={trail.id} value={trail.id}>
                          {trail.label}
                        </option>
                      ))}
                    </select>
                  )}
                </Underlined>
                <PowerChips
                  catalog={catalog}
                  agent={agent}
                  errors={field("powers")}
                  onChange={onChange}
                />
              </div>
            </div>

            <div className="grid content-start gap-6">
              <div className="grid gap-3">
                <StatBar label="Vida" value={stats.hitPoints} fill="bg-[#b3202c]" />
                <StatBar label="Sanidade" value={stats.sanity} fill="bg-[#7b2fbe]" unsimulated />
                <StatBar
                  label="Esforço"
                  value={stats.effortPoints}
                  fill="bg-[#d9700f]"
                  unsimulated
                />
              </div>

              <div className="flex items-start gap-6">
                <Defense value={stats.defense} />
                <div className="grid min-w-0 flex-1 gap-3">
                  <Underlined label="Arma" errors={field("weapon")}>
                    {(id, invalid) => (
                      <select
                        id={id}
                        value={agent.weapon}
                        aria-invalid={invalid}
                        onChange={(event) => onChange({ ...agent, weapon: event.target.value })}
                        className={underline}
                      >
                        {weapons.map((weapon) => (
                          <option key={weapon.id} value={weapon.id}>
                            {weapon.label} · {weapon.damage} · {weapon.critical}
                          </option>
                        ))}
                      </select>
                    )}
                  </Underlined>
                  <Underlined label="Proteção" errors={field("protection")}>
                    {(id, invalid) => (
                      <select
                        id={id}
                        value={agent.protection ?? ""}
                        aria-invalid={invalid}
                        onChange={(event) => onChange(withProtection(agent, event.target.value))}
                        className={underline}
                      >
                        <option value="">Nenhuma</option>
                        {protections.map((protection) => (
                          <option key={protection.id} value={protection.id}>
                            {protection.label} · Defesa +{protection.defense}
                          </option>
                        ))}
                      </select>
                    )}
                  </Underlined>
                </div>
              </div>

              <ModificationChips
                catalog={catalog}
                agent={agent}
                errors={field("modifications")}
                onChange={onChange}
              />

              <fieldset className="m-0 grid min-w-0 gap-3 border-0 p-0">
                <legend className={cn(micro, "mb-2")}>Perícias</legend>
                <div className="grid grid-cols-2 gap-x-6 gap-y-3 sm:grid-cols-3">
                  {GRADES.map((grade) => (
                    <Underlined
                      key={grade.id}
                      label={grade.label}
                      errors={field(`grades.${grade.id}`)}
                    >
                      {(id, invalid) => (
                        <select
                          id={id}
                          value={agent.grades[grade.id] ?? 0}
                          aria-invalid={invalid}
                          onChange={(event) => setGrade(grade.id, Number(event.target.value))}
                          className={underline}
                        >
                          {GRADE_LEVELS.map((level) => (
                            <option key={level.value} value={level.value}>
                              {level.label}
                            </option>
                          ))}
                        </select>
                      )}
                    </Underlined>
                  ))}
                </div>
                <FieldErrors messages={field("grades")} />
              </fieldset>
            </div>
          </div>

          <footer className="flex justify-end border-t border-hairline px-4 py-3 sm:px-6">
            <button type="button" className="btn btn--secondary" onClick={suggest}>
              Usar ficha sugerida
            </button>
          </footer>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}

function Portrait({ agent }: { agent: WithPortrait }) {
  const box =
    "size-20 flex-none overflow-hidden rounded-sm border border-line-strong bg-panel sm:size-28";
  if (agent.portrait)
    return <img src={agent.portrait} alt={`Retrato de ${agent.name}`} className={box} />;
  return (
    <span className={cn(box, "grid place-items-center text-muted")} aria-hidden="true">
      <UserRound className="size-3/5" strokeWidth={1.25} />
    </span>
  );
}

/** Small caps label over an underline-only control, with the server messages beneath. */
function Underlined(props: {
  label: string;
  errors: string[];
  children: (id: string, invalid: boolean) => ReactNode;
}) {
  const id = useId();
  return (
    <div className="grid min-w-0 content-start gap-0.5">
      <label htmlFor={id} className={micro}>
        {props.label}
      </label>
      {props.children(id, props.errors.length > 0)}
      <FieldErrors messages={props.errors} />
    </div>
  );
}

function StatBar(props: { label: string; value: number; fill: string; unsimulated?: boolean }) {
  return (
    <div className="grid gap-1">
      <div className="flex items-center justify-center gap-1.5">
        <span className="font-display text-card leading-none font-semibold">{props.label}</span>
        {props.unsimulated && <Hint label={`${props.label}: não simulado`} text="não simulado" />}
      </div>
      <div
        className={cn(
          "figure grid h-9 place-items-center rounded-sm text-card text-white",
          props.fill,
        )}
        aria-label={`${props.label} ${props.value} de ${props.value}`}
        role="img"
      >
        <span aria-hidden="true">
          {props.value}/{props.value}
        </span>
      </div>
    </div>
  );
}

function Defense({ value }: { value: number }) {
  return (
    <div className="grid flex-none justify-items-center gap-1">
      <div className="relative grid size-20 place-items-center">
        <svg viewBox="0 0 64 72" className="absolute inset-0 size-full" aria-hidden="true">
          <path
            d="M32 3 L59 12 V34 C59 52 47 63 32 69 C17 63 5 52 5 34 V12 Z"
            fill="none"
            stroke="currentColor"
            strokeWidth="3"
            strokeLinejoin="round"
          />
        </svg>
        <span className="relative font-display text-h3 font-bold">{value}</span>
      </div>
      <span className="font-display text-card leading-none font-semibold">Defesa</span>
      <span className="text-label text-muted">10 + AGI + equip.</span>
    </div>
  );
}
