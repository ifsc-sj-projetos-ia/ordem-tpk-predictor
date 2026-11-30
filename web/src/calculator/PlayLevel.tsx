import * as ToggleGroup from "@radix-ui/react-toggle-group";
import { Coffee, Crosshair, Eye, type LucideIcon } from "lucide-react";

export interface IconLevel {
  id: string;
  label: string;
  icon: LucideIcon;
}

/** The agents' play level, the λ they choose with (docs/adr/0013). */
export const PLAY_LEVELS: (IconLevel & { tactics: number })[] = [
  { id: "casual", tactics: 2, label: "Agentes casuais", icon: Coffee },
  { id: "atenta", tactics: 5, label: "Agentes atentos", icon: Eye },
  { id: "otimizada", tactics: 15, label: "Agentes otimizados", icon: Crosshair },
];

/** One option of a level pill: the one picked is marked in blood, the way surprise is. */
export const levelOption =
  "grid size-7 cursor-pointer place-items-center rounded-full text-muted transition-colors duration-150 hover:text-ink data-[state=on]:bg-accent/20 data-[state=on]:text-danger data-[state=on]:shadow-[inset_0_0_0_1px_var(--danger-text)] max-lg:size-11";

/** Three icons in a pill; picking the one already on keeps it on. */
export function LevelPick({
  levels,
  current,
  label,
  onPick,
}: {
  levels: IconLevel[];
  current: string;
  label: string;
  onPick: (id: string) => void;
}) {
  return (
    <ToggleGroup.Root
      type="single"
      value={current}
      onValueChange={(id) => id && onPick(id)}
      aria-label={label}
      className="flex flex-none items-center rounded-full border border-line-strong bg-bg p-0.5"
    >
      {levels.map(({ id, label: name, icon: Icon }) => (
        <ToggleGroup.Item
          key={id}
          value={id}
          aria-label={name}
          title={name}
          className={levelOption}
        >
          <Icon className="size-3.5" strokeWidth={1.8} aria-hidden="true" />
        </ToggleGroup.Item>
      ))}
    </ToggleGroup.Root>
  );
}

/** Three icons beside the party's NEX: how carefully the agents play. */
export function PlayLevel({
  tactics,
  onChange,
}: {
  tactics: number;
  onChange: (tactics: number) => void;
}) {
  const current = PLAY_LEVELS.find((option) => option.tactics === tactics)?.id ?? "atenta";
  return (
    <LevelPick
      levels={PLAY_LEVELS}
      current={current}
      label="Nível de jogo dos agentes"
      onPick={(id) => {
        const picked = PLAY_LEVELS.find((option) => option.id === id);
        if (picked) onChange(picked.tactics);
      }}
    />
  );
}
