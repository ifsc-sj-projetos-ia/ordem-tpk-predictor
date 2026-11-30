import { Dices, RotateCcw, Shuffle } from "lucide-react";
import { useState } from "react";
import { cn } from "../shared/cn";
import { ChalkRing } from "../shared/Mark";

const HOST_ART = "/art/threats/host.webp";
const smallButton =
  "grid size-8 flex-none cursor-pointer place-items-center rounded-full border border-line-strong text-muted transition-colors duration-150 hover:border-danger hover:text-ink disabled:cursor-wait max-lg:size-11";

/**
 * O Anfitrião draws the encounter: the big round button draws party and threats, the small one
 * keeps the party and draws only the threats, the last one puts back the starting encounter. Each
 * draw spins the portrait once.
 */
export function HostDice({
  onDraw,
  onReset,
  canKeepParty,
}: {
  onDraw: (keepParty: boolean) => Promise<void>;
  onReset: () => Promise<void>;
  canKeepParty: boolean;
}) {
  const [busy, setBusy] = useState(false);
  // a new key restarts the one-shot spin on every click
  const [turn, setTurn] = useState(0);
  const run = async (action: () => Promise<void>) => {
    setBusy(true);
    try {
      await action();
    } catch {
      // a failed draw leaves the encounter as it was; the button is ready again
    } finally {
      setBusy(false);
    }
  };
  const draw = (keepParty: boolean) => {
    setTurn((t) => t + 1);
    return run(() => onDraw(keepParty));
  };
  const roll = turn > 0 && "motion-reduce:animate-none";
  return (
    <div className="flex items-end gap-1">
      <button
        type="button"
        className="group relative size-14 flex-none cursor-pointer rounded-full text-danger transition-transform duration-150 hover:scale-105 active:scale-95 disabled:cursor-wait"
        onClick={() => draw(false)}
        disabled={busy}
        aria-busy={busy}
        aria-label="Sortear encontro"
        title="O Anfitrião escolhe"
      >
        <span
          key={turn}
          className={cn(
            "absolute inset-1 overflow-hidden rounded-full",
            roll,
            turn && "animate-host-roll",
          )}
        >
          <img src={HOST_ART} alt="" width={512} height={512} className="size-full object-cover" />
        </span>
        <ChalkRing />
        <span
          key={`dice-${turn}`}
          className={cn(
            "absolute -right-1 -bottom-1 grid size-6 place-items-center rounded-full border border-line-strong bg-panel text-ink group-hover:text-danger",
            roll,
            turn && "animate-dice-shake",
          )}
          aria-hidden="true"
        >
          <Dices className="size-3.5" strokeWidth={1.8} />
        </span>
      </button>
      {canKeepParty && (
        <button
          type="button"
          className={smallButton}
          onClick={() => draw(true)}
          disabled={busy}
          aria-label="Sortear só as ameaças"
          title="Só as ameaças"
        >
          <Shuffle className="size-3.5" aria-hidden="true" />
        </button>
      )}
      <button
        type="button"
        className={smallButton}
        onClick={() => run(onReset)}
        disabled={busy}
        aria-label="Voltar ao encontro inicial"
        title="Encontro inicial"
      >
        <RotateCcw className="size-3.5" aria-hidden="true" />
      </button>
    </div>
  );
}
