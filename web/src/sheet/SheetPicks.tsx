import { Gem, Shield, Sparkles, Sword, type LucideIcon } from "lucide-react";
import type { AgentSheet, Catalog, CatalogModification } from "../api/types";
import { ELEMENT_LABELS } from "../shared/labels";
import { ElementIcon } from "../shared/Mark";
import { FieldErrors, IconText, ToggleChips } from "../shared/ui";
import { modificationFits, withList } from "./sheetEdits";

// The sheet's picks beyond gear: class powers and the modifications and curses on each item.

const ITEMS: Array<{ id: CatalogModification["item"]; label: string; icon: LucideIcon }> = [
  { id: "weapon", label: "Na arma", icon: Sword },
  { id: "protection", label: "Na proteção", icon: Shield },
  { id: "accessory", label: "Acessório amaldiçoado", icon: Gem },
];

interface PicksProps {
  catalog: Catalog;
  agent: AgentSheet;
  errors: string[];
  onChange: (agent: AgentSheet) => void;
}

/** The class powers as chips; the server checks picks per NEX and prerequisites. */
export function PowerChips({ catalog, agent, errors, onChange }: PicksProps) {
  const powers = catalog.classes.find((c) => c.id === agent.class)?.powers ?? [];
  if (!powers.length) return null;
  return (
    <div className="grid gap-1.5">
      <IconText
        icon={Sparkles}
        label="Poderes de classe"
        short="Poderes"
        className="text-small text-muted"
      />
      <ToggleChips
        label="Poderes de classe"
        options={powers}
        value={agent.powers ?? []}
        onChange={(ids) => onChange(withList(agent, "powers", ids))}
        invalid={errors.length > 0}
      />
      <FieldErrors messages={errors} />
    </div>
  );
}

/**
 * One chip row per item: the modifications that fit the sheet's weapon or protection, curses
 * marked by their element and locked below the curse NEX.
 */
export function ModificationChips({ catalog, agent, errors, onChange }: PicksProps) {
  const chosen = agent.modifications ?? [];
  const weapon = catalog.weapons.find((w) => w.id === agent.weapon);
  const cursesLocked = agent.nex < catalog.limits.curse_from_nex;
  const rows = ITEMS.map((item) => {
    const mods = catalog.modifications.filter(
      (mod) =>
        mod.item === item.id &&
        (chosen.includes(mod.id) || modificationFits(mod, weapon, agent.protection)),
    );
    return { ...item, mods };
  }).filter((row) => row.mods.length);
  if (!rows.length) return null;
  const setRow = (rowIds: string[], ids: string[]) =>
    onChange(
      withList(agent, "modifications", [...chosen.filter((id) => !rowIds.includes(id)), ...ids]),
    );
  return (
    <div className="grid gap-2">
      {rows.map((row) => (
        <div key={row.id} className="flex items-start gap-2">
          <IconText icon={row.icon} label={row.label} className="h-8 text-muted max-sm:h-11" />
          <ToggleChips
            label={row.label}
            options={row.mods.map((mod) => ({
              id: mod.id,
              label: mod.element
                ? curseLabel(mod, cursesLocked && catalog.limits.curse_from_nex)
                : mod.label,
              short: mod.label,
              icon: mod.element && <ElementIcon element={mod.element} className="size-3.5" />,
              disabled: Boolean(mod.element) && cursesLocked,
            }))}
            value={chosen.filter((id) => row.mods.some((mod) => mod.id === id))}
            onChange={(ids) =>
              setRow(
                row.mods.map((mod) => mod.id),
                ids,
              )
            }
            invalid={errors.length > 0}
          />
        </div>
      ))}
      <FieldErrors messages={errors} />
    </div>
  );
}

/** "Energética, maldição de Energia", plus the NEX it waits for while locked. */
function curseLabel(mod: CatalogModification, lockedUntil: number | false): string {
  const curse = `${mod.label}, maldição de ${ELEMENT_LABELS[mod.element ?? ""] ?? mod.element}`;
  return lockedUntil ? `${curse} (NEX ${lockedUntil}%+)` : curse;
}
