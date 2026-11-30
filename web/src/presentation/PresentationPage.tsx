import { useQueries, useQuery } from "@tanstack/react-query";
import { useCallback, useEffect, useMemo, useState, type ReactNode } from "react";
import { useLocation, useNavigate } from "react-router";
import type { Catalog, PresentationEncounter, TpkApi } from "../api/types";
import { cn } from "../shared/cn";
import { TopBar } from "../shared/TopBar";
import { micro } from "../shared/ui";
import { useBackend } from "../shared/useBackend";
import { EncounterSlide, type SimulationSlot } from "./EncounterSlide";
import { IntroSlide, ScoreboardSlide, type EncounterPreview } from "./StaticSlides";
import { buildSteps, keyDelta, moveStep, stepFromHash, stepHash, type Step } from "./steps";

export function PresentationPage() {
  const backend = useBackend();
  useEffect(() => {
    document.title = "Ordem · TPK: apresentação de risco de TPK em três combates";
  }, []);
  return (
    <>
      <TopBar mocked={backend.status === "ready" && backend.api.mocked} />
      {backend.status === "ready" ? (
        <Presentation api={backend.api} catalog={backend.catalog} />
      ) : (
        <Stage>
          <IntroSlide
            status={
              backend.status === "loading"
                ? "Carregando os encontros…"
                : "O servidor não respondeu."
            }
          />
        </Stage>
      )}
    </>
  );
}

/** The full-screen frame: at least the screen, taller rather than overlapping if a list wraps. */
function Stage({ children }: { children: ReactNode }) {
  return (
    <section
      className="hero pres h-auto min-h-svh pt-[calc(var(--nav)+32px)] pb-8 max-lg:h-auto"
      data-enter
      aria-labelledby="pres-title"
    >
      <div className="wrap flex h-auto min-h-[calc(100svh-var(--nav)-64px)] flex-col">
        <div className="hero-text grid flex-1 grid-rows-[minmax(0,1fr)_auto] gap-6">{children}</div>
      </div>
    </section>
  );
}

const encounterKey = (encounter: PresentationEncounter) =>
  JSON.stringify({ party: encounter.party, threats: encounter.threats });

export function Presentation({ api, catalog }: { api: TpkApi; catalog: Catalog }) {
  const script = useQuery({
    queryKey: ["presentation", api.mocked],
    queryFn: () => api.presentation(),
    staleTime: Infinity,
  });
  const encounters = useMemo(() => script.data?.encounters ?? [], [script.data]);
  // Same key as the calculator's prediction, so both screens share the cache.
  const predictions = useQueries({
    queries: encounters.map((encounter) => ({
      queryKey: ["predict", api.mocked, encounterKey(encounter)],
      queryFn: () => api.predict({ party: encounter.party, threats: encounter.threats }),
      staleTime: Infinity,
    })),
  });

  // The step lives in the address (#passo-5), so a reload during the presentation resumes in place.
  const location = useLocation();
  const navigate = useNavigate();
  const steps = useMemo(() => buildSteps(encounters.length), [encounters.length]);
  // Until the script loads only the intro exists; the address keeps the step to resume to.
  const index = script.data ? Math.min(stepFromHash(location.hash), steps.length - 1) : 0;
  const step: Step = steps[index] ?? { kind: "intro" };
  const goTo = useCallback(
    (next: number) => navigate({ hash: stepHash(next) }, { replace: true }),
    [navigate],
  );
  const go = useCallback(
    (delta: number) => goTo(moveStep(index, delta, steps.length)),
    [goTo, index, steps.length],
  );
  useSlideKeys(index, steps.length, go);

  // The live call happens once the "O simulador confirma" step is reached, once per encounter.
  const [reached, setReached] = useState<ReadonlySet<number>>(new Set());
  const simulateAt = step.kind === "encounter" && step.phase >= 3 ? step.encounter : null;
  useEffect(() => {
    if (simulateAt !== null)
      setReached((all) => (all.has(simulateAt) ? all : new Set([...all, simulateAt])));
  }, [simulateAt]);
  const simulations = useQueries({
    queries: encounters.map((encounter, i) => ({
      queryKey: ["simulate", api.mocked, encounterKey(encounter)],
      queryFn: () =>
        api.simulate({
          party: encounter.party,
          threats: encounter.threats,
          n: script.data?.simulations ?? 1000,
          seed: script.data?.seed ?? 42,
        }),
      enabled: reached.has(i),
      staleTime: Infinity,
      retry: false,
    })),
  });

  const slot = (i: number): SimulationSlot | undefined => {
    const query = simulations[i];
    if (!query || !reached.has(i)) return undefined;
    if (query.data) return { status: "done", simulation: query.data };
    return query.isError ? { status: "error" } : { status: "running" };
  };

  return (
    <Stage>
      {step.kind === "intro" && (
        <IntroSlide
          status={
            script.isError
              ? "Os encontros não carregaram."
              : script.data
                ? undefined
                : "Carregando os encontros…"
          }
          previews={encounters.map((encounter) => encounterPreview(encounter, catalog))}
          onJump={(encounter) =>
            goTo(steps.findIndex((s) => s.kind === "encounter" && s.encounter === encounter))
          }
        />
      )}
      {step.kind === "encounter" && encounters[step.encounter] && (
        <EncounterSlide
          key={step.encounter}
          catalog={catalog}
          step={step}
          encounter={encounters[step.encounter]!}
          prediction={predictions[step.encounter]?.data}
          simulation={slot(step.encounter)}
        />
      )}
      {step.kind === "metrics" && <ScoreboardSlide scoreboard={script.data?.scoreboard} />}
      <div
        className="flex items-center justify-end gap-4 max-lg:justify-between"
        role="group"
        aria-label="Passos da apresentação"
      >
        <span className={cn(micro, "mr-auto text-pres-small max-lg:hidden")}>
          {step.kind === "encounter" ? `Combate ${step.encounter + 1} de ${encounters.length}` : ""}
        </span>
        <button
          type="button"
          className="btn btn--secondary disabled:cursor-default disabled:opacity-40"
          onClick={() => go(-1)}
          disabled={index === 0}
        >
          Anterior
        </button>
        <span className="min-w-[5ch] text-center font-mono text-xl text-muted" aria-live="polite">
          {index + 1} / {steps.length}
        </span>
        <button
          type="button"
          className="btn btn--primary disabled:cursor-default disabled:opacity-40"
          onClick={() => go(1)}
          disabled={index >= steps.length - 1}
        >
          Próximo
        </button>
      </div>
    </Stage>
  );
}

/** ←/→, PageUp/PageDown (presentation clickers), Space, Enter, Home and End move the slides. */
function useSlideKeys(index: number, total: number, go: (delta: number) => void) {
  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      const target = event.target instanceof Element ? event.target : null;
      if (target?.closest("input, select, textarea")) return;
      // A focused button already answers Enter and Space with its own click.
      if ((event.key === " " || event.key === "Enter") && target?.closest("button, a")) return;
      const delta = keyDelta(event.key, index, total);
      if (delta === null) return;
      event.preventDefault();
      go(delta);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [go, index, total]);
}

/** "4 agentes · NEX 25 · VD 100": the size of a scripted fight, for the intro list. */
export function encounterPreview(
  encounter: PresentationEncounter,
  catalog: Catalog,
): EncounterPreview {
  const nexes = [...new Set(encounter.party.map((agent) => agent.nex))].sort((a, b) => a - b);
  const nex = nexes.length > 1 ? `${nexes[0]}–${nexes.at(-1)}` : String(nexes[0] ?? "—");
  const vd = encounter.threats.reduce(
    (sum, pick) =>
      sum + (catalog.threats.find((t) => t.id === pick.id)?.challenge_value ?? 0) * pick.count,
    0,
  );
  const agents = encounter.party.length === 1 ? "1 agente" : `${encounter.party.length} agentes`;
  return {
    title: encounter.title,
    summary: `${agents} · NEX ${nex} · VD ${vd}`,
  };
}
