import * as Dialog from "@radix-ui/react-dialog";
import { useQuery } from "@tanstack/react-query";
import { UserPlus, X } from "lucide-react";
import type { TpkApi } from "../api/types";
import { AgentPortrait } from "../shared/Portrait";
import { iconButton } from "../shared/ThemeToggle";
import { readyAgents, type ReadyAgent } from "./roster";

interface AgentRosterProps {
  api: TpkApi;
  taken: string[];
  onPick: (agent: ReadyAgent) => void;
  onCustom: () => void;
  onClose: () => void;
}

// The name sits over the portrait's foot, so a tile is a square and three rows of eight fit a
// 650 px tall window without scrolling.
const caption =
  "absolute inset-x-0 bottom-0 bg-gradient-to-t from-black/90 via-black/70 to-transparent px-2 pt-5 pb-1.5 font-display text-small leading-tight font-semibold text-white";

const tile =
  "group relative block w-full cursor-pointer overflow-hidden border border-hairline bg-void p-0 text-left transition-[border-color,transform] duration-150 hover:-translate-y-0.5 hover:border-danger active:translate-y-px disabled:cursor-default disabled:opacity-35 disabled:hover:translate-y-0 disabled:hover:border-hairline";

/** The agent roster: every ready agent as a portrait, plus a custom sheet. */
export function AgentRoster({ api, taken, onPick, onCustom, onClose }: AgentRosterProps) {
  const presets = useQuery({
    queryKey: ["presets", api.mocked],
    queryFn: () => api.presets(),
    staleTime: Infinity,
  });
  const agents = presets.data ? readyAgents(presets.data) : [];
  return (
    <Dialog.Root open onOpenChange={(open) => !open && onClose()}>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-[60] bg-black/75" />
        <Dialog.Content
          className="fixed top-1/2 left-1/2 z-[61] grid max-h-[86dvh] w-[min(1040px,calc(100vw-32px))] -translate-x-1/2 -translate-y-1/2 grid-rows-[auto_minmax(0,1fr)] gap-4 border border-accent/70 bg-bg p-5 text-ink shadow-[0_0_80px_var(--haze)]"
          aria-describedby={undefined}
        >
          <div className="flex items-center justify-between gap-4">
            <Dialog.Title className="font-display text-h3 leading-none font-semibold">
              Agentes
            </Dialog.Title>
            <Dialog.Close className={iconButton} aria-label="Fechar">
              <X className="size-[18px]" aria-hidden="true" />
            </Dialog.Close>
          </div>
          <ul className="grid grid-cols-3 gap-2 overflow-y-auto sm:grid-cols-5 lg:grid-cols-8">
            <li>
              <button type="button" className={tile} onClick={onCustom}>
                <span className="grid aspect-square place-items-center border border-dashed border-line-strong pb-6 text-danger">
                  <UserPlus className="size-1/3" strokeWidth={1.25} aria-hidden="true" />
                </span>
                <span className={caption}>
                  <span className="line-clamp-2">Agente personalizado</span>
                </span>
              </button>
            </li>
            {agents.map((agent) => (
              <li key={agent.name}>
                <button
                  type="button"
                  className={tile}
                  onClick={() => onPick(agent)}
                  disabled={taken.includes(agent.name)}
                >
                  <AgentPortrait
                    cls={agent.cls}
                    portrait={agent.portrait}
                    className="scratched transition-transform duration-200 group-hover:scale-[1.03]"
                  />
                  <span className={caption}>
                    <span className="line-clamp-2">{agent.name}</span>
                  </span>
                </button>
              </li>
            ))}
          </ul>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
