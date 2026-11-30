import { Ghost, Swords, UserRoundX } from "lucide-react";
import type { Surprise } from "../api/types";
import { LevelPick, type IconLevel } from "./PlayLevel";

/** Who starts surprised (docs/api.md): only the simulation plays it out. */
export const SURPRISES: (IconLevel & { id: Surprise })[] = [
  { id: "none", label: "Sem surpresa", icon: Swords },
  { id: "party", label: "Agentes surpreendidos", icon: UserRoundX },
  { id: "threats", label: "Ameaças surpreendidas", icon: Ghost },
];

/** Three icons in a pill beside the GM's style, on the threats' panel. */
export function SurprisePick({
  surprise,
  onChange,
}: {
  surprise: Surprise;
  onChange: (surprise: Surprise) => void;
}) {
  return (
    <LevelPick
      levels={SURPRISES}
      current={surprise}
      label="Surpresa"
      onPick={(id) => onChange(id as Surprise)}
    />
  );
}
