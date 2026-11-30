import { useEffect, useState } from "react";
import type { TrajectoryPoint } from "../api/types";
import { cn } from "../shared/cn";

/** How long the model takes to add up its trees on screen. */
export const REPLAY_MS = 800;
/** Glyphs around the ring; each stands for an equal share of the booster's trees. */
const GLYPHS = 24;

/**
 * Where the replay stands at `progress` (0 to 1): the real trajectory point reached by then,
 * with trees added at a steady pace. `replayAt(points, 1)` is the last point, the full model.
 */
export function replayAt(points: TrajectoryPoint[], progress: number): TrajectoryPoint {
  const index = Math.min(points.length - 1, Math.floor(progress * points.length));
  return points[index] as TrajectoryPoint;
}

// No matchMedia (jsdom) counts as reduced: the number lands directly, as it did before.
export function motionAllowed(): boolean {
  return window.matchMedia?.("(prefers-reduced-motion: no-preference)").matches === true;
}

/**
 * Replays `points` once each time a new trajectory arrives. Returns the point on screen, or
 * undefined once the replay is over (or skipped), when the caller shows its final answer.
 */
export function useTrajectoryReplay(points?: TrajectoryPoint[]): TrajectoryPoint | undefined {
  const [replay, setReplay] = useState({ points, progress: 1 });
  // Reset during render, not in the effect, so the first paint already shows the first tree.
  if (replay.points !== points)
    setReplay({ points, progress: points?.length && motionAllowed() ? 0 : 1 });
  const running = replay.points === points && replay.progress < 1;
  useEffect(() => {
    if (!running) return;
    let frame = 0;
    const start = performance.now();
    const step = (now: number) => {
      const progress = Math.min(1, (now - start) / REPLAY_MS);
      setReplay({ points, progress });
      if (progress < 1) frame = requestAnimationFrame(step);
    };
    frame = requestAnimationFrame(step);
    return () => cancelAnimationFrame(frame);
  }, [points, running]);
  return running && points?.length ? replayAt(points, replay.progress) : undefined;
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
