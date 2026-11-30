import { useEffect, useState } from "react";
import type { ModelEstimate, TrajectoryPoint, TreePath } from "../api/types";
import { cn } from "../shared/cn";
import { formatDecimal } from "../shared/format";
import { featureLabel } from "../shared/labels";

/** How long the model walks its sampled trees on screen, all of them together. */
export const PATH_MS = 960;
/** How long the model takes to add up its trees on screen. */
export const REPLAY_MS = 800;
/** Glyphs around the ring; each stands for an equal share of the booster's trees. */
const GLYPHS = 24;
// Within one tree's turn: the branches grow first, then the route lights node by node.
const DRAW_SHARE = 0.35;
const LIGHT_SHARE = 0.55;
// The last tree shrinks into the ring over the first part of the count.
const SINK_SHARE = 0.35;

const clamp01 = (x: number) => Math.min(1, Math.max(0, x));

/**
 * Where the replay stands at `progress` (0 to 1): the real trajectory point reached by then,
 * with trees added at a steady pace. `replayAt(points, 1)` is the last point, the full model.
 */
export function replayAt(points: TrajectoryPoint[], progress: number): TrajectoryPoint {
  const index = Math.min(points.length - 1, Math.floor(progress * points.length));
  return points[index] as TrajectoryPoint;
}

/**
 * One sampled tree on screen: `drawn` share of its branches grown, `lit` nodes of the route lit
 * (the leaf is the last), `sink` share of its fall into the ring.
 */
export interface TreeFrame {
  path: TreePath;
  drawn: number;
  lit: number;
  sink: number;
}

/** The reveal at one instant: a tree being walked, the number counting, or both as it sinks. */
export interface RevealFrame {
  point?: TrajectoryPoint;
  tree?: TreeFrame;
}

const walkMs = (paths?: TreePath[]) => (paths?.length ? PATH_MS : 0);

function walkingTree(paths: TreePath[], elapsed: number): TreeFrame {
  const slot = PATH_MS / paths.length;
  const index = Math.min(paths.length - 1, Math.floor(elapsed / slot));
  const path = paths[index] as TreePath;
  const local = (elapsed - index * slot) / slot;
  const lit = Math.floor(clamp01((local - DRAW_SHARE) / LIGHT_SHARE) * (path.steps.length + 1));
  return { path, drawn: clamp01(local / DRAW_SHARE), lit, sink: 0 };
}

/**
 * The reveal `elapsed` ms after the answer landed: the sampled trees one after another, then
 * the trajectory replay while the last tree sinks. `revealAt(points, [], 0).point === points[0]`
 */
export function revealAt(
  points: TrajectoryPoint[] | undefined,
  paths: TreePath[] | undefined,
  elapsed: number,
): RevealFrame {
  const walk = walkMs(paths);
  if (paths?.length && elapsed < walk) return { tree: walkingTree(paths, elapsed) };
  const progress = (elapsed - walk) / REPLAY_MS;
  const last = paths?.at(-1);
  const tree =
    last && progress < SINK_SHARE
      ? { path: last, drawn: 1, lit: last.steps.length + 1, sink: progress / SINK_SHARE }
      : undefined;
  return { point: points?.length ? replayAt(points, progress) : undefined, tree };
}

// No matchMedia (jsdom) counts as reduced: the number lands directly, as it did before.
export function motionAllowed(): boolean {
  return window.matchMedia?.("(prefers-reduced-motion: no-preference)").matches === true;
}

const revealMs = (model?: ModelEstimate) =>
  walkMs(model?.tree_paths) + (model?.trajectory?.length ? REPLAY_MS : 0);

/**
 * Plays the reveal once each time a new model answer arrives. Returns the frame on screen, or
 * undefined once it is over (or skipped), when the caller shows its final answer.
 */
export function useModelReveal(model?: ModelEstimate): RevealFrame | undefined {
  const [reveal, setReveal] = useState({ model, elapsed: Infinity });
  const total = revealMs(model);
  // Reset during render, not in the effect, so the first paint already shows the first frame.
  if (reveal.model !== model)
    setReveal({ model, elapsed: total && motionAllowed() ? 0 : Infinity });
  const running = reveal.model === model && reveal.elapsed < total;
  useEffect(() => {
    if (!running) return;
    let frame = 0;
    const start = performance.now();
    const step = (now: number) => {
      // a frame is stamped with when it began, which can be before `start`
      const elapsed = Math.max(0, now - start);
      setReveal({ model, elapsed });
      if (elapsed < total) frame = requestAnimationFrame(step);
    };
    frame = requestAnimationFrame(step);
    return () => cancelAnimationFrame(frame);
  }, [model, running, total]);
  return running ? revealAt(model?.trajectory, model?.tree_paths, reveal.elapsed) : undefined;
}

// A generic tree three splits deep, the model's trees in general while it waits for an answer.
const SKETCH = [0, 1, 2].flatMap((level) =>
  Array.from({ length: 2 ** level }, (_, i) => {
    const gap = 80 / 2 ** level;
    return { level, x: 10 + gap * (i + 0.5), y: 12 + level * 26, dx: gap / 4 };
  }),
);

/** A decision tree drawing itself split by split, over and over, while the answer is on its way. */
export function GrowingTree({ faint }: { faint: boolean }) {
  return (
    <svg
      viewBox="0 0 100 100"
      className={cn(
        "growing-tree pointer-events-none absolute inset-[16%] text-danger",
        faint && "opacity-25",
      )}
      fill="none"
      stroke="currentColor"
      aria-hidden="true"
    >
      {SKETCH.map(({ level, x, y, dx }) => (
        <g
          key={`${level}-${x}`}
          className="animate-tree-grow motion-reduce:animate-none"
          style={{ animationDelay: `${level * 160}ms` }}
        >
          <circle cx={x} cy={y} r={3} strokeWidth={2} pathLength={1} strokeDasharray={1} />
          <path
            d={`M${x} ${y + 3}L${x - dx} ${y + 26}M${x} ${y + 3}L${x + dx} ${y + 26}`}
            strokeWidth={1.6}
            pathLength={1}
            strokeDasharray={1}
          />
        </g>
      ))}
    </svg>
  );
}

interface Spot {
  x: number;
  y: number;
}

// The deeper the split, the closer its branches, like a tree drawn on paper.
function routeLayout(path: TreePath): { route: Spot[]; ghosts: Spot[] } {
  const dy = Math.min(16, 70 / Math.max(1, path.steps.length));
  const route: Spot[] = [{ x: 50, y: 6 }];
  const ghosts: Spot[] = [];
  path.steps.forEach((step, i) => {
    const { x, y } = route[i] as Spot;
    const spread = 26 * 0.62 ** i;
    const side = step.went_left ? -1 : 1;
    route.push({ x: x + side * spread, y: y + dy });
    ghosts.push({ x: x - side * spread, y: y + dy });
  });
  return { route, ghosts };
}

/** The split just reached on the route, as "Grupo cai em > 3". */
function stepLabel(path: TreePath, lit: number): string | undefined {
  const step = path.steps[Math.min(lit, path.steps.length) - 1];
  if (!step) return undefined;
  return `${featureLabel(step)} ${step.went_left ? "≤" : ">"} ${formatDecimal(step.threshold)}`;
}

/** The branch not taken at split `i`, and its stub node. */
function GhostBranch({
  from,
  to,
  offset,
  shown,
}: {
  from: Spot;
  to: Spot;
  offset: number;
  shown: number;
}) {
  return (
    <g className="text-line-strong">
      <path
        d={`M${from.x} ${from.y}L${to.x} ${to.y}`}
        strokeWidth={1.2}
        pathLength={1}
        strokeDasharray={1}
        strokeDashoffset={offset}
      />
      <circle cx={to.x} cy={to.y} r={1.6} opacity={shown} />
    </g>
  );
}

/**
 * One of the booster's real trees as the encounter meets it: every split on its route with both
 * branches, the route lighting up in red down to the leaf, the split just reached named below.
 * A filled leaf pushes the risk up, a hollow one pulls it down.
 */
export function DecisionRoute({ path, drawn, lit, sink }: TreeFrame) {
  const { route, ghosts } = routeLayout(path);
  const depth = path.steps.length;
  const offset = (i: number) => 1 - clamp01(drawn * depth - i);
  const label = stepLabel(path, lit);
  return (
    <span
      className="decision-route pointer-events-none absolute inset-[12%]"
      style={{ opacity: 1 - sink, transform: `scale(${1 - 0.7 * sink})` }}
      aria-hidden="true"
      data-tree={path.tree}
    >
      <svg viewBox="0 0 100 100" className="size-full" fill="none" stroke="currentColor">
        {path.steps.map((_, i) => {
          const [from, to] = [route[i], route[i + 1]] as [Spot, Spot];
          const on = lit > i + 1;
          return (
            <g key={i}>
              <GhostBranch from={from} to={ghosts[i] as Spot} offset={offset(i)} shown={drawn} />
              <path
                d={`M${from.x} ${from.y}L${to.x} ${to.y}`}
                data-lit={on || undefined}
                className={on ? "text-danger" : "text-line-strong"}
                strokeWidth={on ? 2.4 : 1.2}
                pathLength={1}
                strokeDasharray={1}
                strokeDashoffset={offset(i)}
              />
            </g>
          );
        })}
        {route.map(({ x, y }, i) => {
          const leaf = i === depth;
          const on = lit > i;
          return (
            <circle
              key={i}
              cx={x}
              cy={y}
              r={leaf ? 3.6 : 2.4}
              data-lit={on || undefined}
              className={on ? "text-danger" : "text-line-strong"}
              fill={on && !(leaf && path.leaf_value < 0) ? "currentColor" : "var(--bg)"}
              strokeWidth={1.4}
              opacity={drawn * depth >= i ? 1 : 0}
            />
          );
        })}
      </svg>
      {label && (
        <span className="route-label absolute inset-x-[-24%] -bottom-1 truncate text-center text-[11px] leading-none text-ink">
          {label}
        </span>
      )}
    </span>
  );
}

/**
 * The booster's trees as small glyphs around the ring: they light up as the replay adds them,
 * sweep while a new answer is on its way, and stay lit at rest. `lit` is the share added (0-1).
 */
export function TreeRing({ lit, thinking }: { lit: number; thinking: boolean }) {
  const on = Math.round(lit * GLYPHS);
  return (
    <span className="pointer-events-none absolute inset-0" aria-hidden="true">
      {Array.from({ length: GLYPHS }, (_, i) => {
        const angle = (i / GLYPHS) * 2 * Math.PI;
        return (
          <svg
            key={i}
            viewBox="0 0 10 10"
            data-lit={i < on || undefined}
            className={cn(
              "tree-glyph absolute size-[8%] -translate-1/2 transition-opacity duration-75",
              i < on ? "text-danger" : "text-line-strong opacity-60",
              thinking && "animate-tree-think motion-reduce:animate-none",
            )}
            style={{
              left: `${50 + 46 * Math.sin(angle)}%`,
              top: `${50 - 46 * Math.cos(angle)}%`,
              animationDelay: thinking ? `${(i * 960) / GLYPHS}ms` : undefined,
            }}
          >
            {/* a decision tree: one split, two leaves */}
            <path
              d="M5 3.2v1.6M5 4.8 2.2 8M5 4.8 7.8 8"
              stroke="currentColor"
              strokeWidth="1.3"
              fill="none"
            />
            <circle cx="5" cy="2.2" r="1.6" fill="currentColor" />
            <circle cx="2.2" cy="8.2" r="1.2" fill="currentColor" />
            <circle cx="7.8" cy="8.2" r="1.2" fill="currentColor" />
          </svg>
        );
      })}
    </span>
  );
}
