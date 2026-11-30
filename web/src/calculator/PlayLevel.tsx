import * as ToggleGroup from "@radix-ui/react-toggle-group";
import { Coffee, Crosshair, Eye, type LucideIcon } from "lucide-react";

/** The table's play level, the λ both sides choose with (docs/adr/0013). */
export const PLAY_LEVELS: { id: string; tactics: number; label: string; icon: LucideIcon }[] = [
  { id: "casual", tactics: 2, label: "Mesa casual", icon: Coffee },
  { id: "atenta", tactics: 5, label: "Mesa atenta", icon: Eye },
  { id: "otimizada", tactics: 15, label: "Mesa otimizada", icon: Crosshair },
];

const level =
  "grid size-8 cursor-pointer place-items-center rounded-full text-muted transition-colors duration-150 hover:text-ink data-[state=on]:bg-accent/15 data-[state=on]:text-ink max-lg:size-11";

/** Three icons: how carefully the agents and the GM play; one level for both sides. */
export function PlayLevel({
  tactics,
  onChange,
}: {
  tactics: number;
  onChange: (tactics: number) => void;
}) {
  const current = PLAY_LEVELS.find((option) => option.tactics === tactics)?.id ?? "atenta";
  return (
    <ToggleGroup.Root
      type="single"
      value={current}
      onValueChange={(id) => {
        const picked = PLAY_LEVELS.find((option) => option.id === id);
        if (picked) onChange(picked.tactics);
      }}
      aria-label="Nível de jogo da mesa"
      className="flex items-center rounded-full border border-line-strong p-0.5"
    >
      {PLAY_LEVELS.map(({ id, label, icon: Icon }) => (
        <ToggleGroup.Item key={id} value={id} aria-label={label} title={label} className={level}>
          <Icon className="size-3.5" strokeWidth={1.8} aria-hidden="true" />
        </ToggleGroup.Item>
      ))}
    </ToggleGroup.Root>
  );
}
