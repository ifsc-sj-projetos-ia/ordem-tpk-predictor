import { useCallback, useEffect, useMemo, useState } from "react";
import type { Catalog, Prediction, PresentationScript, Simulation, TpkApi } from "../api/types";
import { SIMULATION_COUNT, SIMULATION_SEED } from "../calculator/usePrediction";
import { TopBar } from "../shared/TopBar";
import { useBackend } from "../shared/useBackend";
import { EncounterSlide } from "./EncounterSlide";
import { IntroSlide, MetricsSlide } from "./StaticSlides";
import { buildSteps, keyDelta, moveStep, type Step } from "./steps";

export function PresentationPage() {
  const backend = useBackend();
  return (
    <>
      <TopBar screen="presentation" mocked={backend.status === "ready" && backend.api.mocked} />
      <main id="top">
        {backend.status === "ready" ? (
          <Presentation api={backend.api} catalog={backend.catalog} />
        ) : (
          <section className="hero pres" data-enter aria-labelledby="pres-title">
            <div className="wrap">
              <div className="hero-text pres__stage">
                <IntroSlide
                  status={
                    backend.status === "loading"
                      ? "Carregando os encontros…"
                      : "O servidor não respondeu."
                  }
                />
              </div>
            </div>
          </section>
        )}
      </main>
    </>
  );
}

export type SimulationSlot =
  { status: "running" } | { status: "done"; simulation: Simulation } | { status: "error" };

export function Presentation({ api, catalog }: { api: TpkApi; catalog: Catalog }) {
  const [script, setScript] = useState<PresentationScript | null>(null);
  const [failed, setFailed] = useState(false);
  const [predictions, setPredictions] = useState<Record<number, Prediction>>({});
  const [simulations, setSimulations] = useState<Record<number, SimulationSlot>>({});
  const [index, setIndex] = useState(0);

  useEffect(() => {
    let live = true;
    api
      .presentation()
      .then((loaded) => {
        if (!live) return;
        setScript(loaded);
        loaded.encounters.forEach((encounter, i) =>
          api
            .predict({ party: encounter.party, threats: encounter.threats })
            .then((prediction) => live && setPredictions((all) => ({ ...all, [i]: prediction }))),
        );
      })
      .catch(() => live && setFailed(true));
    return () => {
      live = false;
    };
  }, [api]);

  const steps = useMemo(() => buildSteps(script?.encounters.length ?? 0), [script]);
  const step: Step = steps[index] ?? { kind: "intro" };
  const go = useCallback(
    (delta: number) => setIndex((i) => moveStep(i, delta, steps.length)),
    [steps.length],
  );

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      const target = event.target instanceof Element ? event.target : null;
      if (target?.closest("input, select, textarea")) return;
      // A focused button already answers Enter and Space with its own click.
      if ((event.key === " " || event.key === "Enter") && target?.closest("button, a, summary"))
        return;
      const delta = keyDelta(event.key, index, steps.length);
      if (delta === null) return;
      event.preventDefault();
      go(delta);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [go, index, steps.length]);

  // The live call happens when the "O simulador confirma" step is reached, once per encounter.
  const simulateAt = step.kind === "encounter" && step.phase >= 3 ? step.encounter : null;
  useEffect(() => {
    if (simulateAt === null || !script || simulations[simulateAt]) return;
    const encounter = script.encounters[simulateAt];
    if (!encounter) return;
    setSimulations((all) => ({ ...all, [simulateAt]: { status: "running" } }));
    api
      .simulate({
        party: encounter.party,
        threats: encounter.threats,
        n: SIMULATION_COUNT,
        seed: SIMULATION_SEED,
      })
      .then((simulation) =>
        setSimulations((all) => ({ ...all, [simulateAt]: { status: "done", simulation } })),
      )
      .catch(() => setSimulations((all) => ({ ...all, [simulateAt]: { status: "error" } })));
  }, [api, script, simulateAt, simulations]);

  return (
    <section className="hero pres" data-enter aria-labelledby="pres-title">
      <div className="wrap">
        <div className="hero-text pres__stage">
          {step.kind === "intro" && (
            <IntroSlide
              status={
                failed
                  ? "Os encontros não carregaram."
                  : script
                    ? undefined
                    : "Carregando os encontros…"
              }
            />
          )}
          {step.kind === "encounter" && script?.encounters[step.encounter] && (
            <EncounterSlide
              key={step.encounter}
              catalog={catalog}
              step={step}
              number={step.encounter + 1}
              total={script.encounters.length}
              encounter={script.encounters[step.encounter]!}
              prediction={predictions[step.encounter]}
              simulation={simulations[step.encounter]}
            />
          )}
          {step.kind === "metrics" && <MetricsSlide metrics={script?.metrics ?? null} />}
          <nav className="pres__controls" aria-label="Passos da apresentação">
            <button
              type="button"
              className="btn btn--secondary"
              onClick={() => go(-1)}
              disabled={index === 0}
            >
              Anterior
            </button>
            <span className="pres__counter num" aria-live="polite">
              {index + 1} / {steps.length}
            </span>
            <button
              type="button"
              className="btn btn--primary"
              onClick={() => go(1)}
              disabled={index >= steps.length - 1}
            >
              Próximo
            </button>
          </nav>
        </div>
      </div>
    </section>
  );
}
