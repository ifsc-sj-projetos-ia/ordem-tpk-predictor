import * as Dialog from "@radix-ui/react-dialog";
import * as ToggleGroup from "@radix-ui/react-toggle-group";
import { X } from "lucide-react";
import { useState, type ReactNode } from "react";
import type {
  AgentSheet,
  AttributeId,
  Catalog,
  ClassId,
  GradeId,
  Problem,
  TpkApi,
} from "../api/types";
import { cn } from "../shared/cn";
import { ATTRIBUTES, CLASS_ORDER, GRADE_LEVELS, GRADES } from "../shared/labels";
import { AgentPortrait } from "../shared/Portrait";
import { iconButton } from "../shared/TopBar";
import { FieldErrors, Stepper } from "../shared/ui";
import { agentField, messagesAt, messagesUnder } from "./problems";
import { sheetStats } from "./sheetStats";

// The agent sheet, laid out like a paper Ordem sheet: portrait and identity on top, the five
// attributes on a pentagram, the pools as bars, defense in a shield, then only the combat
// fields the simulator reads.

interface AgentSheetProps {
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
  const kept = agent.protection && allowed.protections.includes(agent.protection);
  return withProtection({ ...agent, class: cls, weapon }, kept ? agent.protection : undefined);
}

/** The sheet with this protection, or with no `protection` key at all (the API never sends null). */
export function withProtection(agent: AgentSheet, protection?: string): AgentSheet {
  const rest = { ...agent };
  delete rest.protection;
  return protection ? { ...rest, protection } : rest;
}

const fieldLabel = "text-[11px] font-semibold tracking-[0.12em] text-muted uppercase";
const underline =
  "h-10 w-full min-w-0 border-0 border-b border-line-strong bg-transparent px-0 text-body text-ink transition-colors duration-150 hover:border-ink focus:border-danger [&>option]:bg-panel";

export function AgentSheetDialog(props: AgentSheetProps) {
  const { api, catalog, agent, index, problems, onChange, onClose } = props;
  const field = (path: string) => messagesAt(problems, agentField(index, path));
  const cls = catalog.classes.find((c) => c.id === agent.class);
  const weapons = catalog.weapons.filter((w) => cls?.weapons.includes(w.id));
  const protections = catalog.protections.filter((p) => cls?.protections.includes(p.id));
  const setGrade = (id: GradeId, value: number) =>
    onChange({ ...agent, grades: { ...agent.grades, [id]: value } });
  const suggest = async () =>
    onChange({ ...(await api.suggestAgent(agent.class, agent.nex)), name: agent.name });

  return (
    <Dialog.Root open onOpenChange={(open) => !open && onClose()}>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-[60] bg-black/75" />
        <Dialog.Content
          className="fixed top-1/2 left-1/2 z-[61] max-h-[92dvh] w-[min(1040px,calc(100vw-32px))] -translate-x-1/2 -translate-y-1/2 overflow-y-auto border border-accent/50 bg-panel text-ink shadow-[0_0_80px_var(--haze)]"
          aria-describedby={undefined}
        >
          <Dialog.Title className="sr-only">Ficha de {agent.name}</Dialog.Title>
          <header className="grid grid-cols-[auto_minmax(0,1fr)_auto] items-start gap-5 border-b border-hairline p-5">
            <AgentPortrait
              cls={agent.class}
              portrait={agent.portrait}
              className="size-20 border border-hairline sm:size-24"
            />
            <div className="grid gap-x-6 gap-y-3 sm:grid-cols-3">
              <Field label="Agente" htmlFor="agent-name" className="sm:col-span-3">
                <input
                  id="agent-name"
                  type="text"
                  value={agent.name}
                  onChange={(event) => onChange({ ...agent, name: event.target.value })}
                  className={cn(underline, "text-[22px] font-bold")}
                />
              </Field>
              <Field label="Classe" htmlFor="agent-class">
                <select
                  id="agent-class"
                  value={agent.class}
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
              </Field>
              <Field label="NEX" htmlFor="agent-nex" errors={field("nex")}>
                <select
                  id="agent-nex"
                  value={agent.nex}
                  onChange={(event) => onChange({ ...agent, nex: Number(event.target.value) })}
                  className={underline}
                >
                  {catalog.nex_levels.map((level) => (
                    <option key={level} value={level}>
                      {level}%
                    </option>
                  ))}
                </select>
              </Field>
              <div className="flex items-end">
                <button type="button" className="btn btn--secondary rounded-none" onClick={suggest}>
                  Usar ficha sugerida
                </button>
              </div>
            </div>
            <Dialog.Close className={iconButton} aria-label="Fechar a ficha">
              <X className="size-[18px]" aria-hidden="true" />
            </Dialog.Close>
          </header>

          <div className="grid gap-8 p-5 md:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
            <div className="grid content-start gap-6">
              <Pentagram agent={agent} problems={problems} index={index} onChange={onChange} />
              <Pools agent={agent} catalog={catalog} />
            </div>
            <div className="grid content-start gap-6">
              <DefenseShield agent={agent} catalog={catalog} />
              <div className="grid gap-x-6 gap-y-4 sm:grid-cols-2">
                <Field label="Arma" htmlFor="agent-weapon" errors={field("weapon")}>
                  <select
                    id="agent-weapon"
                    value={agent.weapon}
                    onChange={(event) => onChange({ ...agent, weapon: event.target.value })}
                    className={underline}
                  >
                    {weapons.map((weapon) => (
                      <option key={weapon.id} value={weapon.id}>
                        {weapon.label} · {weapon.damage} · {weapon.critical}
                      </option>
                    ))}
                  </select>
                </Field>
                <Field label="Proteção" htmlFor="agent-protection" errors={field("protection")}>
                  <select
                    id="agent-protection"
                    value={agent.protection ?? ""}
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
                </Field>
              </div>
              <fieldset className="m-0 grid min-w-0 gap-3 border-0 p-0">
                <legend className={cn(fieldLabel, "mb-1")}>Perícias de combate</legend>
                {GRADES.map((grade) => (
                  <div
                    key={grade.id}
                    className="grid grid-cols-[7rem_minmax(0,1fr)] items-center gap-3 border-b border-hairline pb-2"
                  >
                    <span className="text-small font-semibold">{grade.label}</span>
                    <ToggleGroup.Root
                      type="single"
                      value={String(agent.grades[grade.id] ?? 0)}
                      onValueChange={(value) => value && setGrade(grade.id, Number(value))}
                      aria-label={grade.label}
                      className="flex flex-wrap gap-x-3"
                    >
                      {GRADE_LEVELS.map((level) => (
                        <ToggleGroup.Item
                          key={level.value}
                          value={String(level.value)}
                          className="min-h-9 cursor-pointer border-0 border-b-2 border-transparent bg-transparent px-0.5 text-small text-muted transition-colors hover:text-ink data-[state=on]:border-danger data-[state=on]:font-semibold data-[state=on]:text-ink"
                        >
                          {level.label}
                        </ToggleGroup.Item>
                      ))}
                    </ToggleGroup.Root>
                    <FieldErrors messages={field(`grades.${grade.id}`)} className="col-span-full" />
                  </div>
                ))}
              </fieldset>
            </div>
          </div>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}

function Field({
  label,
  htmlFor,
  errors = [],
  className,
  children,
}: {
  label: string;
  htmlFor: string;
  errors?: string[];
  className?: string;
  children: ReactNode;
}) {
  return (
    <div className={cn("grid min-w-0 content-start gap-0.5", className)}>
      <label htmlFor={htmlFor} className={fieldLabel}>
        {label}
      </label>
      {children}
      <FieldErrors messages={errors} />
    </div>
  );
}

// The five attributes on the points of a pentagon, Agility on top, clockwise as on the paper
// sheet: Agility, Intellect, Vigor, Presence, Strength.
const PENTAGRAM_ORDER: AttributeId[] = ["agility", "intellect", "vigor", "presence", "strength"];

const vertex = (i: number) => {
  const angle = ((-90 + 72 * i) * Math.PI) / 180;
  return { x: 50 + 37 * Math.cos(angle), y: 50 + 37 * Math.sin(angle) };
};

function Pentagram({
  agent,
  problems,
  index,
  onChange,
}: {
  agent: AgentSheet;
  problems: Problem[];
  index: number;
  onChange: (agent: AgentSheet) => void;
}) {
  const [chosen, setChosen] = useState<AttributeId>("agility");
  const attribute = ATTRIBUTES.find((a) => a.id === chosen) ?? ATTRIBUTES[0]!;
  const errorsOf = (id: AttributeId) => messagesAt(problems, agentField(index, `attributes.${id}`));
  const points = PENTAGRAM_ORDER.map((_, i) => vertex(i));
  const star = [0, 2, 4, 1, 3].map((i) => `${points[i]!.x},${points[i]!.y}`).join(" ");

  return (
    <fieldset className="m-0 grid min-w-0 justify-items-center gap-3 border-0 p-0">
      <legend className={cn(fieldLabel, "mb-1 justify-self-start")}>Atributos</legend>
      <div className="relative aspect-square w-full max-w-[340px]">
        <svg viewBox="0 0 100 100" className="absolute inset-0 size-full" aria-hidden="true">
          <g fill="none" stroke="var(--danger-text)" strokeOpacity="0.55" strokeWidth="0.6">
            <circle cx="50" cy="50" r="47" />
            <polygon points={points.map((p) => `${p.x},${p.y}`).join(" ")} />
            <polygon points={star} strokeOpacity="0.3" />
          </g>
        </svg>
        <img
          src="/apple-touch-icon.png"
          alt=""
          width={180}
          height={180}
          className="absolute inset-[31%] size-[38%] rounded-full opacity-90"
        />
        {PENTAGRAM_ORDER.map((id, i) => {
          const meta = ATTRIBUTES.find((a) => a.id === id)!;
          const { x, y } = points[i]!;
          const invalid = errorsOf(id).length > 0;
          return (
            <button
              key={id}
              type="button"
              className={cn(
                "absolute grid size-[24%] -translate-x-1/2 -translate-y-1/2 cursor-pointer place-content-center rounded-full border-2 bg-[#0a0a0a] text-center leading-none transition-[border-color,transform] duration-150 hover:scale-105",
                chosen === id ? "border-danger" : "border-[#e9e2d2]/70",
                invalid && "border-danger bg-accent/25",
              )}
              style={{ left: `${x}%`, top: `${y}%` }}
              onClick={() => setChosen(id)}
              aria-label={`${meta.label} ${agent.attributes[id]}`}
              aria-pressed={chosen === id}
            >
              <span className="text-[clamp(20px,3vw,30px)] font-bold">{agent.attributes[id]}</span>
              <span className="mt-1 text-[10px] font-semibold tracking-[0.1em] text-muted">
                {meta.short}
              </span>
            </button>
          );
        })}
      </div>
      <div className="flex items-center gap-4">
        <span className="min-w-[6rem] text-right font-semibold">{attribute.label}</span>
        <Stepper
          value={agent.attributes[chosen]}
          max={5}
          onChange={(value) =>
            onChange({ ...agent, attributes: { ...agent.attributes, [chosen]: value } })
          }
          decreaseLabel={`Diminuir ${attribute.label}`}
          increaseLabel={`Aumentar ${attribute.label}`}
          invalid={errorsOf(chosen).length > 0}
        />
      </div>
      <FieldErrors
        messages={messagesUnder(problems, agentField(index, "attributes"))}
        className="text-center"
      />
    </fieldset>
  );
}

function Pools({ agent, catalog }: { agent: AgentSheet; catalog: Catalog }) {
  const stats = sheetStats(agent, catalog);
  const bars = [
    { label: "Vida", value: stats.hitPoints, color: "var(--el-blood)", simulated: true },
    { label: "Sanidade", value: stats.sanity, color: "#7b2fd0", simulated: false },
    { label: "Esforço", value: stats.effort, color: "#d96a0b", simulated: false },
  ];
  return (
    <div className="grid gap-3">
      {bars.map((bar) => (
        <div key={bar.label} title={bar.simulated ? undefined : "Não simulado"}>
          <p className="mb-1 flex items-baseline justify-center gap-2 text-[11px] font-semibold tracking-[0.12em] uppercase">
            {bar.label}
            {!bar.simulated && (
              <span className="tracking-normal text-muted normal-case">não simulado</span>
            )}
          </p>
          <p
            className="grid h-9 place-items-center font-mono text-[17px] font-semibold text-white"
            style={{ background: bar.color, opacity: bar.simulated ? 1 : 0.7 }}
          >
            {bar.value}/{bar.value}
          </p>
        </div>
      ))}
    </div>
  );
}

function DefenseShield({ agent, catalog }: { agent: AgentSheet; catalog: Catalog }) {
  const stats = sheetStats(agent, catalog);
  return (
    <div className="flex items-center gap-4">
      <div className="relative grid size-24 flex-none place-items-center">
        <svg viewBox="0 0 64 72" className="absolute inset-0 size-full" aria-hidden="true">
          <path
            d="M32 3 59 12v20c0 18-12 30-27 37C17 62 5 50 5 32V12z"
            fill="#0a0a0a"
            stroke="#e9e2d2"
            strokeWidth="2.5"
          />
        </svg>
        <span className="relative font-mono text-[32px] font-bold">{stats.defense}</span>
      </div>
      <div>
        <p className="text-[13px] font-bold tracking-[0.12em] uppercase">Defesa</p>
        <p className="text-small text-muted">10 + AGI + equip.</p>
        <p className="font-mono text-small">
          10 + {agent.attributes.agility} + {stats.armor}
        </p>
      </div>
    </div>
  );
}
