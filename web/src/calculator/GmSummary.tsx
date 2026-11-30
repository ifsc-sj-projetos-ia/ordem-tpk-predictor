import { useQuery } from "@tanstack/react-query";
import { Flame, HeartCrack, Hourglass, Minus, Plus, Skull, type LucideIcon } from "lucide-react";
import type { ReactNode } from "react";
import type { Catalog, Encounter, Simulation, TpkApi } from "../api/types";
import { sweptThreat } from "../model/chartData";
import { SWEEP_MAX } from "../model/EncounterStats";
import { cn } from "../shared/cn";
import { formatPercent } from "../shared/format";
import { ElementIcon } from "../shared/Mark";
import { AgentPortrait, ThreatPortrait } from "../shared/Portrait";
import { verdictFor } from "../shared/risk";
import { verdictTextClass } from "../shared/ui";
import type { SimulationState } from "./usePrediction";

interface GmSummaryProps {
  api: TpkApi;
  catalog: Catalog;
  encounter: Encounter;
  simulation: SimulationState;
  onStep: (id: string, delta: 1 | -1) => void;
}

/**
 * What the game master acts on, under the two numbers: who is likely to fall, how long the
 * fight lasts, which threat does the damage, and one threat more or less.
 */
export function GmSummary({ api, catalog, encounter, simulation, onStep }: GmSummaryProps) {
  if (!encounter.threats.length || !encounter.party.length) return null;
  const done = simulation.status === "done" ? simulation : undefined;
  const sim = done?.simulation;
  const shares = [...(sim?.threats ?? [])]
    .filter((share) => encounter.threats.some((t) => t.id === share.id))
    .sort((a, b) => b.damage_share - a.damage_share);
  const tuned = shares[0]?.id ?? sweptThreat(encounter);
  return (
    <div
      className={cn(
        "grid gap-x-5 gap-y-3 border-y border-line py-3 transition-opacity duration-150 sm:grid-cols-[minmax(0,1fr)_auto]",
        done?.busy && "opacity-60",
      )}
      aria-busy={simulation.status === "running" || done?.busy || undefined}
    >
      <Block icon={HeartCrack} title="Quem corre risco">
        <AtRisk encounter={encounter} simulation={sim} />
      </Block>
      <Block icon={Hourglass} title="Duração">
        <Duration simulation={sim} />
      </Block>
      <Block icon={Flame} title="Mais perigosa">
        <Dangerous catalog={catalog} shares={shares} />
      </Block>
      {tuned && (
        <Tuning api={api} catalog={catalog} encounter={encounter} id={tuned} onStep={onStep} />
      )}
    </div>
  );
}

function Block({
  icon: Icon,
  title,
  children,
}: {
  icon: LucideIcon;
  title: string;
  children: ReactNode;
}) {
  return (
    <section className="grid min-w-0 content-start gap-1.5" aria-label={title}>
      <h3 className="flex items-center gap-1.5 text-small leading-none text-muted">
        <Icon className="size-3.5 text-danger" strokeWidth={1.6} aria-hidden="true" />
        {title}
      </h3>
      {children}
    </section>
  );
}

const pending = <span className="figure text-body text-line-strong">—</span>;

/** One portrait per agent with a bar for going down and its darker part for dying. */
function AtRisk({ encounter, simulation }: { encounter: Encounter; simulation?: Simulation }) {
  const risks = (simulation?.agents ?? []).filter(
    (risk) => encounter.party[risk.index]?.name === risk.name,
  );
  if (!risks.length) return pending;
  const worst = Math.max(...risks.map((risk) => risk.p_down));
  return (
    <ul className="flex flex-wrap gap-3">
      {risks.map((risk) => {
        const agent = encounter.party[risk.index]!;
        const riskiest = worst > 0 && risk.p_down === worst;
        return (
          <li
            key={risk.index}
            className={cn("grid w-14 gap-1 min-[1600px]:w-16", !riskiest && "opacity-75")}
            title={agent.name}
          >
            <span className="sr-only">
              {`${agent.name}: cai em ${formatPercent(risk.p_down)}, morre em ${formatPercent(risk.p_dead)}`}
            </span>
            <AgentPortrait
              cls={agent.class}
              portrait={agent.portrait}
              className={cn(
                "size-14 border min-[1600px]:size-16",
                riskiest
                  ? "border-danger shadow-[0_0_12px_-2px_var(--danger-text)]"
                  : "border-line",
              )}
            />
            <span className="relative h-1 overflow-hidden bg-line" aria-hidden="true">
              <span
                className="absolute inset-y-0 left-0 bg-danger/45"
                style={{ width: `${risk.p_down * 100}%` }}
              />
              <span
                className="absolute inset-y-0 left-0 bg-danger"
                style={{ width: `${risk.p_dead * 100}%` }}
              />
            </span>
            <span className="grid gap-0.5 text-small leading-none" aria-hidden="true">
              <span className={cn("figure text-body", riskiest ? "text-danger" : "text-ink")}>
                {formatPercent(risk.p_down)}
              </span>
              <span
                className={cn(
                  "figure inline-flex items-center gap-0.5 text-muted",
                  risk.p_dead === 0 && "invisible",
                )}
              >
                <Skull className="size-3" strokeWidth={1.6} />
                {formatPercent(risk.p_dead)}
              </span>
            </span>
          </li>
        );
      })}
    </ul>
  );
}

/** The typical number of rounds, with the usual spread beside it. */
function Duration({ simulation }: { simulation?: Simulation }) {
  if (!simulation) return pending;
  const { median, p10, p90 } = simulation.rounds;
  const [low, high] = [Math.round(p10), Math.round(p90)];
  const spread = low === high ? undefined : `${low}–${high}`;
  return (
    <p className="flex items-baseline gap-2 whitespace-nowrap" title="rodadas por combate">
      <span className="figure text-[28px] leading-none text-ink">{Math.round(median)}</span>
      <span className="text-small text-muted">
        {spread ? `rodadas · ${spread}` : Math.round(median) === 1 ? "rodada" : "rodadas"}
      </span>
    </p>
  );
}

/** The threat that deals the most damage, large; the rest as thin bars under it. */
function Dangerous({
  catalog,
  shares,
}: {
  catalog: Catalog;
  shares: Array<{ id: string; damage_share: number }>;
}) {
  const [top, ...rest] = shares;
  if (!top) return pending;
  const threat = (id: string) => catalog.threats.find((t) => t.id === id);
  const first = threat(top.id);
  return (
    <div className="grid gap-1.5">
      <div className="flex items-center gap-3">
        <ThreatPortrait
          id={top.id}
          element={first?.element}
          portrait={first?.portrait}
          className="size-12 flex-none min-[1600px]:size-16 border border-danger"
        />
        <div className="grid min-w-0 flex-1 gap-1">
          <p className="flex items-baseline justify-between gap-2">
            <span className="truncate font-display text-card leading-none font-semibold">
              {first?.label ?? top.id}
            </span>
            <span className="figure text-body text-danger">{formatPercent(top.damage_share)}</span>
          </p>
          <ShareBar share={top.damage_share} strong />
        </div>
      </div>
      {rest.slice(0, 3).map((share) => (
        <p key={share.id} className="flex items-center gap-2" title={threat(share.id)?.label}>
          <span className="sr-only">{threat(share.id)?.label}</span>
          <ThreatPortrait
            id={share.id}
            element={threat(share.id)?.element}
            portrait={threat(share.id)?.portrait}
            className="size-6 flex-none border border-line"
          />
          <ShareBar share={share.damage_share} />
          <span className="figure w-9 text-right text-small text-muted">
            {formatPercent(share.damage_share)}
          </span>
        </p>
      ))}
    </div>
  );
}

function ShareBar({ share, strong }: { share: number; strong?: boolean }) {
  return (
    <span className="relative h-1 flex-1 overflow-hidden bg-line" aria-hidden="true">
      <span
        className={cn("absolute inset-y-0 left-0", strong ? "bg-danger" : "bg-ink/50")}
        style={{ width: `${share * 100}%` }}
      />
    </span>
  );
}

/**
 * One copy less and one more of a threat, each with the model's TPK for it; a click applies it.
 * Reads the same sweep the "E se" chart draws, so it costs no extra request.
 */
function Tuning({
  api,
  catalog,
  encounter,
  id,
  onStep,
}: {
  api: TpkApi;
  catalog: Catalog;
  encounter: Encounter;
  id: string;
  onStep: (id: string, delta: 1 | -1) => void;
}) {
  const vary = { kind: "threat_count" as const, id, max: SWEEP_MAX };
  const sweep = useQuery({
    queryKey: ["sweep", api.mocked, JSON.stringify(encounter), vary],
    queryFn: ({ signal }) => api.sweep({ ...encounter, vary }, signal),
    staleTime: Infinity,
    retry: false,
  });
  const count = encounter.threats.find((t) => t.id === id)?.count ?? 0;
  const total = encounter.threats.reduce((sum, t) => sum + t.count, 0);
  const at = (x: number) => sweep.data?.points.find((point) => point.x === x)?.p_tpk ?? undefined;
  const threat = catalog.threats.find((t) => t.id === id);
  const label = threat?.label ?? id;
  const options: Array<{ delta: 1 | -1; p?: number; allowed: boolean }> = [
    { delta: -1, p: at(count - 1), allowed: count > 1 },
    { delta: 1, p: at(count + 1), allowed: total < catalog.limits.max_threats },
  ];
  return (
    <section className="grid content-start gap-1.5" aria-label="Ajuste rápido">
      <h3 className="flex items-center gap-1.5 text-small leading-none text-muted">
        <ElementIcon element={threat?.element} className="size-3.5" />
        <span className="max-w-40 truncate">{label}</span>
      </h3>
      <div className="flex gap-2">
        {options.map(({ delta, p, allowed }) => {
          const Icon = delta > 0 ? Plus : Minus;
          return (
            <button
              key={delta}
              type="button"
              disabled={!allowed || p === undefined}
              onClick={() => onStep(id, delta)}
              aria-label={`${delta > 0 ? "Mais um" : "Um a menos"}: ${label}${p === undefined ? "" : `, TPK ${formatPercent(p)}`}`}
              className="inline-flex h-9 min-w-20 cursor-pointer items-center justify-between gap-2 rounded-sm border border-line-strong px-2 transition-colors duration-150 hover:enabled:border-danger disabled:cursor-default disabled:opacity-35 max-sm:h-11"
            >
              <Icon className="size-3.5 text-muted" aria-hidden="true" />
              <span
                className={cn(
                  "figure text-body",
                  p === undefined ? "text-line-strong" : verdictTextClass(verdictFor(p).id),
                )}
              >
                {p === undefined ? "—" : formatPercent(p)}
              </span>
            </button>
          );
        })}
      </div>
    </section>
  );
}
