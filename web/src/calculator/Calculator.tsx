import { useEffect, useReducer, useRef, useState } from "react";
import type { AgentSheet, Catalog, TpkApi } from "../api/types";
import { CLASS_ORDER } from "../shared/labels";
import { ThemeToggle } from "../shared/ThemeToggle";
import { useBackend } from "../shared/useBackend";
import { SheetEditor } from "../sheet/SheetEditor";
import { AgentRoster } from "./AgentRoster";
import { DEFAULT_NEX, startingEncounter, useRememberedEncounter } from "./currentEncounter";
import { HostDice } from "./HostDice";
import { EMPTY_ENCOUNTER, encounterReducer, nextAgentName, sharedNex } from "./encounterState";
import { PartySide } from "./PartySide";
import { PickedThreats } from "./PickedThreats";
import { ResultsPanel } from "./ResultsPanel";
import { sheetNearNex, type ReadyAgent } from "./roster";
import { ThreatRoster } from "./ThreatRoster";
import { usePrediction, useSimulation } from "./usePrediction";

export function CalculatorPage() {
  const backend = useBackend();
  useEffect(() => {
    document.title = "Ordem · TPK: previsão de risco de TPK para mestres de Ordem Paranormal";
  }, []);
  return (
    // The app fills the viewport on a desktop and never scrolls as a page: only the threat
    // catalog and the results tabs scroll inside their columns. A phone stacks and scrolls.
    <div className="calc stage flex min-h-dvh flex-col lg:h-dvh lg:overflow-hidden">
      <a className="skip-link" href="#calc">
        Pular para o conteúdo
      </a>
      <h1 className="sr-only">Ordem · TPK: previsão de TPK em Ordem Paranormal</h1>
      {backend.status === "ready" ? (
        <Calculator api={backend.api} catalog={backend.catalog} />
      ) : (
        <BackendStatus backend={backend} />
      )}
    </div>
  );
}

function BackendStatus({
  backend,
}: {
  backend: Exclude<ReturnType<typeof useBackend>, { status: "ready" }>;
}) {
  if (backend.status === "loading")
    return (
      <p className="p-6 text-muted" role="status">
        Carregando o catálogo…
      </p>
    );
  return (
    <div className="grid justify-items-start gap-4 p-6 text-muted" role="alert">
      <p>O servidor não respondeu. Rode o backend e tente de novo.</p>
      <button type="button" className="btn btn--secondary" onClick={backend.retry}>
        Tentar de novo
      </button>
    </div>
  );
}

export function Calculator({ api, catalog }: { api: TpkApi; catalog: Catalog }) {
  const [encounter, dispatch] = useReducer(encounterReducer, EMPTY_ENCOUNTER);
  const remembered = useRememberedEncounter(api, catalog);
  const [current, setCurrent] = useState(0);
  // Bumped by every draw and reset: remounting the party replays its entrance, so a new party
  // visibly arrives even when the names repeat.
  const [draws, setDraws] = useState(0);
  const [editing, setEditing] = useState<number | null>(null);
  const [choosing, setChoosing] = useState(false);
  // The party as it was before the last removal, so one click brings the agent back.
  const [removedFrom, setRemovedFrom] = useState<AgentSheet[] | null>(null);
  const prediction = usePrediction(api, encounter);
  const simulation = useSimulation(api, encounter, prediction.prediction?.valid !== false);

  // Load the remembered encounter once, then remember every change, so leaving for the model
  // screen and coming back keeps the fight as it was.
  const loaded = useRef(false);
  const { encounter: start, remember } = remembered;
  useEffect(() => {
    if (loaded.current || !start) return;
    loaded.current = true;
    dispatch({ type: "load", ...start });
  }, [start]);
  useEffect(() => {
    if (loaded.current && encounter !== EMPTY_ENCOUNTER) remember(encounter);
  }, [encounter, remember]);

  const problems = prediction.prediction?.problems ?? [];
  const partyNex = sharedNex(encounter.party) ?? encounter.party[0]?.nex ?? DEFAULT_NEX;
  const shownAgent = Math.min(current, Math.max(0, encounter.party.length - 1));

  const join = (agent: AgentSheet) => {
    dispatch({ type: "add_agent", agent });
    setCurrent(encounter.party.length);
    setChoosing(false);
  };

  const pickReady = (agent: ReadyAgent) => join(sheetNearNex(agent, partyNex));

  const addCustom = async () => {
    const cls = CLASS_ORDER[encounter.party.length % CLASS_ORDER.length] ?? "combatant";
    const agent = await api.suggestAgent(cls, partyNex);
    join({ ...agent, name: nextAgentName(encounter.party) });
    setEditing(encounter.party.length);
  };

  const setPartyNex = async (nex: number) => {
    const party = await Promise.all(
      encounter.party.map(async (agent) => ({
        ...(await api.suggestAgent(agent.class, nex)),
        name: agent.name,
        ...(agent.portrait ? { portrait: agent.portrait } : {}),
      })),
    );
    dispatch({ type: "replace_party", party });
  };

  const randomize = async (keepParty: boolean) => {
    const party = encounter.party;
    const drawn = await api.randomEncounter(keepParty ? { keep_party: true, party } : {});
    dispatch({
      type: "load",
      party: keepParty ? party : drawn.party,
      threats: drawn.threats,
      surprise: drawn.surprise,
    });
    if (!keepParty) {
      setCurrent(0);
      setDraws((n) => n + 1);
    }
  };

  const reset = async () => {
    dispatch({ type: "load", ...(await startingEncounter(api, catalog)) });
    setCurrent(0);
    setDraws((n) => n + 1);
  };

  const step = (id: string, delta: 1 | -1) =>
    dispatch({ type: "step_threat", id, delta, max: catalog.limits.max_threats });

  const editingAgent = editing === null ? undefined : encounter.party[editing];

  return (
    <>
      <div
        id="calc"
        className="grid flex-1 gap-8 p-4 lg:min-h-0 lg:grid-cols-[clamp(216px,16vw,320px)_minmax(0,1fr)_clamp(400px,34vw,620px)] lg:gap-6 lg:px-6 lg:py-5"
      >
        <div className="flex flex-col gap-6 lg:min-h-0 lg:overflow-y-auto">
          <PartySide
            key={draws}
            catalog={catalog}
            party={encounter.party}
            current={shownAgent}
            problems={problems}
            onPick={setCurrent}
            onAdd={() => setChoosing(true)}
            onEdit={setEditing}
            onRemove={(index) => {
              setRemovedFrom(encounter.party);
              dispatch({ type: "remove_agent", index });
            }}
            onUndo={
              removedFrom
                ? () => {
                    dispatch({ type: "replace_party", party: removedFrom });
                    setRemovedFrom(null);
                  }
                : undefined
            }
            onPartyNex={setPartyNex}
            tactics={encounter.party_tactics}
            onTactics={(tactics) => dispatch({ type: "set_tactics", tactics })}
          />
          <PickedThreats
            catalog={catalog}
            threats={encounter.threats}
            problems={problems}
            onRemove={(id) => step(id, -1)}
            gmStyle={encounter}
            onGmStyle={(style) => dispatch({ type: "set_gm_style", style })}
            surprise={encounter.surprise}
            onSurprise={(surprise) => dispatch({ type: "set_surprise", surprise })}
          />
          {/* The table itself: O Anfitrião's dice on the left, the lights on the right.
              pb-1: room for the dice badge that hangs below the host button. */}
          <div className="mt-auto flex flex-wrap items-end gap-2 border-t border-line pt-3 pb-1">
            <HostDice
              onDraw={randomize}
              onReset={reset}
              canKeepParty={encounter.party.length > 0}
            />
            {api.mocked && (
              <span className="rounded-sm border border-dashed border-line-strong px-2 py-1 text-label leading-none whitespace-nowrap text-muted">
                dados de exemplo
              </span>
            )}
            <ThemeToggle className="ml-auto size-11 lg:size-9" />
          </div>
        </div>
        <ThreatRoster catalog={catalog} threats={encounter.threats} onStep={step} />
        <ResultsPanel
          api={api}
          catalog={catalog}
          encounter={encounter}
          prediction={prediction}
          simulation={simulation.state}
          onSimulate={simulation.run}
          onStep={step}
        />
      </div>
      {choosing && (
        <AgentRoster
          api={api}
          taken={encounter.party.map((agent) => agent.name)}
          onPick={pickReady}
          onCustom={addCustom}
          onClose={() => setChoosing(false)}
        />
      )}
      {editingAgent && editing !== null && (
        <SheetEditor
          api={api}
          catalog={catalog}
          agent={editingAgent}
          index={editing}
          problems={problems}
          onChange={(agent: AgentSheet) =>
            dispatch({ type: "replace_agent", index: editing, agent })
          }
          open
          onOpenChange={(open) => !open && setEditing(null)}
        />
      )}
    </>
  );
}
