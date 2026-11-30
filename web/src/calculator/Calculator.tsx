import { useEffect, useReducer, useState } from "react";
import type { AgentSheet, Catalog, Encounter, Presets, ThreatPick, TpkApi } from "../api/types";
import { CLASS_ORDER } from "../shared/labels";
import { TopBar } from "../shared/TopBar";
import { useBackend } from "../shared/useBackend";
import { AgentDrawer } from "./AgentDrawer";
import { EMPTY_ENCOUNTER, encounterReducer, nextAgentName } from "./encounterState";
import { PartyPanel } from "./PartyPanel";
import { ResultPanel } from "./ResultPanel";
import { ThreatPanel } from "./ThreatPanel";
import { usePrediction, useSimulation } from "./usePrediction";

export function CalculatorPage() {
  const backend = useBackend();
  useEffect(() => {
    document.title = "Ordem · TPK: calculadora de risco para mestres de Ordem Paranormal";
  }, []);
  return (
    <>
      <TopBar mocked={backend.status === "ready" && backend.api.mocked} />
      <section
        className="hero calc max-xl:h-auto max-xl:min-h-svh"
        data-enter
        aria-labelledby="calc-title"
      >
        <div className="wrap max-xl:h-auto">
          <div className="hero-text grid grid-cols-12 gap-x-[var(--gutter)] gap-y-4 max-sm:flex max-sm:flex-col xl:h-full xl:grid-rows-[auto_minmax(0,1fr)]">
            <h1
              id="calc-title"
              className="col-span-full text-[22px] font-medium tracking-[-0.02em] sm:text-h3"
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
      <p className="col-span-full text-muted" role="status">
        Carregando o catálogo…
      </p>
    );
  return (
    <div className="col-span-full grid justify-items-start gap-4 text-muted" role="alert">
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
  const [editing, setEditing] = useState<number | null>(null);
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

  const addAgent = async () => {
    const cls = CLASS_ORDER[encounter.party.length % CLASS_ORDER.length] ?? "combatant";
    const nex = encounter.party[0]?.nex ?? DEFAULT_NEX;
    const agent = await api.suggestAgent(cls, nex);
    dispatch({ type: "add_agent", agent: { ...agent, name: nextAgentName(encounter.party) } });
  };

  const setPartyNex = async (nex: number) => {
    const party = await Promise.all(
      encounter.party.map(async (agent) => ({
        ...(await api.suggestAgent(agent.class, nex)),
        name: agent.name,
      })),
    );
    dispatch({ type: "replace_party", party });
  };

  const editingAgent = editing === null ? undefined : encounter.party[editing];

  return (
    <>
      {/* The result comes first in the reading order: it is the answer, and a phone shows it on
          top; the grid places it in the right column from 640px. */}
      <ResultPanel
        prediction={prediction}
        simulation={simulation.state}
        onSimulate={simulation.run}
      />
      <PartyPanel
        catalog={catalog}
        party={encounter.party}
        problems={problems}
        onAdd={addAgent}
        onEdit={setEditing}
        onRemove={(index) => dispatch({ type: "remove_agent", index })}
        onPartyNex={setPartyNex}
      />
      <ThreatPanel
        catalog={catalog}
        threats={encounter.threats}
        problems={problems}
        onCount={(id, count) => dispatch({ type: "set_threat_count", id, count })}
      />
      {editingAgent && editing !== null && (
        <AgentDrawer
          api={api}
          catalog={catalog}
          agent={editingAgent}
          index={editing}
          problems={problems}
          onChange={(agent: AgentSheet) =>
            dispatch({ type: "replace_agent", index: editing, agent })
          }
          onClose={() => setEditing(null)}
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
