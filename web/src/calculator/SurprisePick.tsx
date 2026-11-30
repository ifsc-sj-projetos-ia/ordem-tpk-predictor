import * as ToggleGroup from "@radix-ui/react-toggle-group";
import { Ghost, Swords, UserRoundX, type LucideIcon } from "lucide-react";
import type { Surprise } from "../api/types";

/** Who starts surprised (docs/api.md): only the simulation plays it out. */
export const SURPRISES: { id: Surprise; label: string; icon: LucideIcon }[] = [
  { id: "none", label: "Sem surpresa", icon: Swords },
  { id: "party", label: "Agentes surpreendidos", icon: UserRoundX },
  { id: "threats", label: "Ameaças surpreendidas", icon: Ghost },
];

const option =
  "grid size-7 cursor-pointer place-items-center rounded-full text-muted transition-colors duration-150 hover:text-ink data-[state=on]:bg-accent/15 data-[state=on]:text-ink max-lg:size-11";

/** Three icons in a pill, the PlayLevel look; vertical on a desktop to sit on a panel edge. */
export function SurprisePick({
  surprise,
  onChange,
  className,
}: {
  surprise: Surprise;
  onChange: (surprise: Surprise) => void;
  className?: string;
}) {
  return (
    <ToggleGroup.Root
      type="single"
      value={surprise}
      onValueChange={(id) => id && onChange(id as Surprise)}
      aria-label="Surpresa"
      className={className}
    >
      {SURPRISES.map(({ id, label, icon: Icon }) => (
        <ToggleGroup.Item key={id} value={id} aria-label={label} title={label} className={option}>
          <Icon className="size-3.5" strokeWidth={1.8} aria-hidden="true" />
        </ToggleGroup.Item>
      ))}
    </ToggleGroup.Root>
  );
}
