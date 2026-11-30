import { Dices, Scale, Skull } from "lucide-react";
import { LevelPick, type IconLevel } from "./PlayLevel";

export interface GmStyle {
  gm_tactics: number;
  gm_mercy: number;
}

/** How the GM plays the threats (docs/adr/0019): at random, sparing the agents a little, or
 * always at whoever has the fewest HP (λ 50 is the API's ∞). */
export const GM_LEVELS: (IconLevel & GmStyle)[] = [
  { id: "aleatorio", gm_tactics: 0, gm_mercy: 0, label: "Mestre aleatório", icon: Dices },
  { id: "equilibrado", gm_tactics: 5, gm_mercy: 0.5, label: "Mestre equilibrado", icon: Scale },
  { id: "otimizado", gm_tactics: 50, gm_mercy: 0, label: "Mestre otimizado", icon: Skull },
];

export const DEFAULT_GM_STYLE: GmStyle = { gm_tactics: 5, gm_mercy: 0.5 };

/** Three icons beside the agents' level: how the GM plays the threats. */
export function GmLevel({ style, onChange }: { style: GmStyle; onChange: (s: GmStyle) => void }) {
  const current =
    GM_LEVELS.find((l) => l.gm_tactics === style.gm_tactics && l.gm_mercy === style.gm_mercy)?.id ??
    "equilibrado";
  return (
    <LevelPick
      levels={GM_LEVELS}
      current={current}
      label="Estilo do mestre"
      onPick={(id) => {
        const picked = GM_LEVELS.find((option) => option.id === id);
        if (picked) onChange({ gm_tactics: picked.gm_tactics, gm_mercy: picked.gm_mercy });
      }}
    />
  );
}
