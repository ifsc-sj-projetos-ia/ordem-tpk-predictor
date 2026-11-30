import { useEffect, useReducer, useState } from "react";
import type { AgentSheet, Catalog, Encounter, Presets, ThreatPick, TpkApi } from "../api/types";
import { CLASS_ORDER } from "../shared/labels";
import { TopBar } from "../shared/TopBar";
import { useBackend } from "../shared/useBackend";
import { SheetEditor } from "../sheet/SheetEditor";
import { AgentRoster } from "./AgentRoster";
import { EMPTY_ENCOUNTER, encounterReducer, nextAgentName, sharedNex } from "./encounterState";
import { PartySide } from "./PartySide";
import { ResultBar } from "./ResultBar";
import { sheetNearNex, type ReadyAgent } from "./roster";
import { ThreatRoster } from "./ThreatRoster";
import { ThreatSide } from "./ThreatSide";
import { usePrediction, useSimulation } from "./usePrediction";

export function CalculatorPage() {
  const backend = useBackend();
  useEffect(() => {
    document.title = "Ordem · TPK: calculadora de risco para mestres de Ordem Paranormal";
  }, []);
  return (
    <>
      <TopBar mocked={backend.status === "ready" && backend.api.mocked} />
      {/* The select screen: one screen tall on a desktop, the result bar fixed under it. --bar is
          the kit's room for a bottom bar; --tile and --hero-portrait size the grid and the two
          big portraits from the screen height, so the whole screen fits without scrolling. */}
      <section
        className="hero calc stage h-auto min-h-svh [--bar:200px] [--hgap:20px] [--hero-portrait:clamp(150px,calc((100svh-530px)*0.8),440px)] [--tile:clamp(64px,min((100svh-400px)/4.4,5.2vw+25px),150px)] lg:h-svh lg:[--bar:124px]"
        data-enter
        aria-labelledby="calc-title"
      >
        <div className="wrap max-lg:h-auto">
          <div className="hero-text flex flex-col gap-4 lg:h-full">
            <h1
              id="calc-title"
              className="text-center text-label font-black tracking-[0.3em] text-ink/80 uppercase"
            >
              Risco de TPK para mestres de Ordem Paranormal
            </h1>
            {backend.status === "ready" ? (
              <Calculator api={backend.api} catalog={backend.catalog} />
            ) : (
              <BackendStatus backend={backend} />
            )}
          </div>
        </div>
      </section>
    </>
  );
}

function BackendStatus({
  backend,
}: {
  backend: Exclude<ReturnType<typeof useBackend>, { status: "ready" }>;
}) {
  if (backend.status === "loading")
    return (
      <p className="text-muted" role="status">
        Carregando o catálogo…
      </p>
    );
  return (
    <div className="grid justify-items-start gap-4 text-muted" role="alert">
      <p>O servidor não respondeu. Rode o backend e tente de novo.</p>
      <button type="button" className="btn btn--secondary" onClick={backend.retry}>
        Tentar de novo
      </button>
    </div>
  );
}

const DEFAULT_NEX = 10;

export function Calculator({ api, catalog }: { api: TpkApi; catalog: Catalog }) {
  const [encounter, dispatch] = useReducer(encounterReducer, EMPTY_ENCOUNTER);
  const [current, setCurrent] = useState(0);
  const [editing, setEditing] = useState<number | null>(null);
  const [choosing, setChoosing] = useState(false);
  const [spot, setSpot] = useState<string | null>(null);
  const prediction = usePrediction(api, encounter);
  const simulation = useSimulation(api, encounter);

  useEffect(() => {
    let live = true;
    startingEncounter(api, catalog).then((start) => live && dispatch({ type: "load", ...start }));
    return () => {
      live = false;
    };
  }, [api, catalog]);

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

  const step = (id: string, delta: 1 | -1) =>
    dispatch({ type: "step_threat", id, delta, max: catalog.limits.max_threats });

  const editingAgent = editing === null ? undefined : encounter.party[editing];

  return (
    <>
      <div className="grid gap-6 lg:min-h-0 lg:flex-1 lg:content-center lg:grid-cols-[minmax(0,1fr)_auto_minmax(0,1fr)] lg:gap-[clamp(16px,2vw,40px)]">
        <PartySide
          catalog={catalog}
          party={encounter.party}
          current={shownAgent}
          problems={problems}
          onPick={setCurrent}
          onAdd={() => setChoosing(true)}
          onEdit={setEditing}
          onRemove={(index) => dispatch({ type: "remove_agent", index })}
          onPartyNex={setPartyNex}
        />
        <ThreatRoster
          catalog={catalog}
          threats={encounter.threats}
          problems={problems}
          onStep={step}
          onSpot={setSpot}
        />
        <ThreatSide
          catalog={catalog}
          threats={encounter.threats}
          spot={spot}
          onRemove={(id) => step(id, -1)}
        />
      </div>
      <ResultBar
        prediction={prediction}
        simulation={simulation.state}
        onSimulate={simulation.run}
      />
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

/** Preset party × scenario pairs, the fairest first: summed VD closest to summed NEX. */
function fairestPairs(presets: Presets, catalog: Catalog): Encounter[] {
  const vd = (threats: ThreatPick[]) =>
    threats.reduce(
      (sum, pick) =>
        sum + (catalog.threats.find((t) => t.id === pick.id)?.challenge_value ?? 0) * pick.count,
      0,
    );
  const gap = ({ party, threats }: Encounter) =>
    Math.abs(vd(threats) - party.reduce((sum, agent) => sum + agent.nex, 0));
  return presets.parties
    .flatMap((p) => presets.scenarios.map((s) => ({ party: p.party, threats: s.threats })))
    .sort((a, b) => gap(a) - gap(b));
}

/** The fairest preset pair the model can answer for, else three suggested agents and no threats. */
export async function startingEncounter(api: TpkApi, catalog: Catalog): Promise<Encounter> {
  try {
    // shortcut: tries the 8 fairest pairs only; scan more if presets grow and all 8 fall outside.
    for (const pair of fairestPairs(await api.presets(), catalog).slice(0, 8)) {
      const answer = await api.predict(pair);
      if (answer.valid && answer.in_training_range) return pair;
    }
  } catch {
    // presets are optional (RF03); fall through to suggestions
  }
  const nex = catalog.nex_levels.includes(DEFAULT_NEX) ? DEFAULT_NEX : (catalog.nex_levels[0] ?? 5);
  const party = await Promise.all(
    CLASS_ORDER.map(async (cls, i) => ({
      ...(await api.suggestAgent(cls, nex)),
      name: `Agente ${i + 1}`,
    })),
  );
  return { party, threats: [] };
}
