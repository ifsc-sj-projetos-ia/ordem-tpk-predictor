import * as Dialog from "@radix-ui/react-dialog";
import * as ToggleGroup from "@radix-ui/react-toggle-group";
import { X } from "lucide-react";
import type { ReactNode } from "react";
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
import { iconButton } from "../shared/TopBar";
import { FieldErrors, NexChips, Stepper } from "../shared/ui";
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
  const kept = agent.protection && allowed.protections.includes(agent.protection);
  return withProtection({ ...agent, class: cls, weapon }, kept ? agent.protection : undefined);
}

/** The sheet with this protection, or with no `protection` key at all (the API never sends null). */
export function withProtection(agent: AgentSheet, protection?: string): AgentSheet {
  const rest = { ...agent };
  delete rest.protection;
  return protection ? { ...rest, protection } : rest;
}

const fieldLabel = "mb-2 p-0 text-small font-medium text-muted";
const control =
  "h-12 rounded-sm border border-line-strong bg-panel px-3 text-body text-ink transition-[border-color,box-shadow] duration-150 focus:border-accent focus:shadow-[0_0_0_3px_color-mix(in_oklab,var(--action)_25%,transparent)]";
const segment =
  "min-h-11 flex-1 cursor-pointer border-l border-line-strong bg-transparent px-2 text-small text-ink transition-colors duration-150 first:border-l-0 hover:bg-ink/8 data-[state=on]:bg-ink data-[state=on]:text-bg";

export function AgentDrawer(props: AgentDrawerProps) {
  const { api, catalog, agent, index, problems, onChange, onClose } = props;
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
    <Dialog.Root open onOpenChange={(open) => !open && onClose()}>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-[60] bg-black/55" />
        <Dialog.Content
          className="fixed inset-y-0 right-0 z-[61] flex h-dvh w-[min(480px,100vw)] animate-drawer-in flex-col border-l border-hairline bg-bg text-ink motion-reduce:animate-none"
          aria-describedby={undefined}
        >
          <div className="flex items-center justify-between gap-4 border-b border-hairline px-6 py-4">
            <Dialog.Title className="text-[22px] font-medium">Ficha de {agent.name}</Dialog.Title>
            <Dialog.Close className={iconButton} aria-label="Fechar a ficha">
              <X className="size-[18px]" aria-hidden="true" />
            </Dialog.Close>
          </div>

          <div className="grid flex-1 content-start gap-6 overflow-y-auto p-6">
            <div className="grid gap-2">
              <label htmlFor="agent-name" className={fieldLabel}>
                Nome
              </label>
              <input
                id="agent-name"
                type="text"
                value={agent.name}
                onChange={(event) => onChange({ ...agent, name: event.target.value })}
                className={control}
              />
            </div>

            <Group legend="Classe">
              <ToggleGroup.Root
                type="single"
                value={agent.class}
                onValueChange={(value) =>
                  value && onChange(withClass(agent, value as ClassId, catalog))
                }
                aria-label="Classe"
                className="flex overflow-hidden rounded-sm border border-line-strong"
              >
                {CLASS_ORDER.map((id) => (
                  <ToggleGroup.Item key={id} value={id} className={segment}>
                    {catalog.classes.find((c) => c.id === id)?.label ?? id}
                  </ToggleGroup.Item>
                ))}
              </ToggleGroup.Root>
            </Group>

            <Group legend="NEX">
              <NexChips
                levels={catalog.nex_levels}
                current={agent.nex}
                onPick={(nex) => onChange({ ...agent, nex })}
                label={`NEX de ${agent.name}`}
              />
              <FieldErrors messages={field("nex")} />
            </Group>

            <Group legend="Atributos">
              <div className="grid gap-2">
                {ATTRIBUTES.map((attribute) => {
                  const errors = field(`attributes.${attribute.id}`);
                  return (
                    <div
                      key={attribute.id}
                      className="grid grid-cols-[minmax(0,1fr)_auto] items-center gap-x-3 gap-y-1"
                    >
                      <span>{attribute.label}</span>
                      <Stepper
                        value={agent.attributes[attribute.id]}
                        max={5}
                        onChange={(value) => setAttribute(attribute.id, value)}
                        decreaseLabel={`Diminuir ${attribute.label}`}
                        increaseLabel={`Aumentar ${attribute.label}`}
                        invalid={errors.length > 0}
                      />
                      <FieldErrors messages={errors} className="col-span-full" />
                    </div>
                  );
                })}
              </div>
              <FieldErrors messages={field("attributes")} />
            </Group>

            <Group legend="Perícias">
              <div className="grid gap-3">
                {GRADES.map((grade) => (
                  <div key={grade.id} className="grid gap-1">
                    <span className="text-small">{grade.label}</span>
                    <ToggleGroup.Root
                      type="single"
                      value={String(agent.grades[grade.id] ?? 0)}
                      onValueChange={(value) => value && setGrade(grade.id, Number(value))}
                      aria-label={grade.label}
                      className="flex overflow-hidden rounded-sm border border-line-strong"
                    >
                      {GRADE_LEVELS.map((level) => (
                        <ToggleGroup.Item
                          key={level.value}
                          value={String(level.value)}
                          className={cn(segment, "text-label")}
                        >
                          {level.label}
                        </ToggleGroup.Item>
                      ))}
                    </ToggleGroup.Root>
                    <FieldErrors messages={field(`grades.${grade.id}`)} />
                  </div>
                ))}
              </div>
            </Group>

            <div className="grid gap-2">
              <label htmlFor="agent-weapon" className={fieldLabel}>
                Arma
              </label>
              <select
                id="agent-weapon"
                value={agent.weapon}
                onChange={(event) => onChange({ ...agent, weapon: event.target.value })}
                className={control}
              >
                {weapons.map((weapon) => (
                  <option key={weapon.id} value={weapon.id}>
                    {weapon.label} · {weapon.damage} · {weapon.critical}
                  </option>
                ))}
              </select>
              <FieldErrors messages={field("weapon")} />
            </div>

            <div className="grid gap-2">
              <label htmlFor="agent-protection" className={fieldLabel}>
                Proteção
              </label>
              <select
                id="agent-protection"
                value={agent.protection ?? ""}
                onChange={(event) => onChange(withProtection(agent, event.target.value))}
                className={control}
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

          <div className="border-t border-hairline px-6 py-4">
            <button type="button" className="btn btn--secondary" onClick={suggest}>
              Usar ficha sugerida
            </button>
          </div>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}

function Group({ legend, children }: { legend: string; children: ReactNode }) {
  return (
    <fieldset className="m-0 grid min-w-0 gap-2 border-0 p-0">
      <legend className={fieldLabel}>{legend}</legend>
      {children}
    </fieldset>
  );
}
