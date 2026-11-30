import type { ClassId } from "../api/types";
import { cn } from "./cn";

// Square portraits for threats and agents. The art, when the server names a file, loads lazily
// inside a fixed square, so a grid never jumps; without art an original placeholder draws in its
// place: a dark square, the element's colour and a sigil-like mark made for this project from the
// threat's id (it copies no sigil or logo of the game), or a class silhouette for an agent.

export const ELEMENT_COLOR: Record<string, string> = {
  blood: "var(--el-blood)",
  death: "var(--el-death)",
  knowledge: "var(--el-knowledge)",
  energy: "var(--el-energy)",
  fear: "var(--el-fear)",
};

export const elementColor = (element?: string | null) =>
  ELEMENT_COLOR[element ?? ""] ?? "var(--el-none)";

const tint = (color: string, percent: number) =>
  `color-mix(in oklab, ${color} ${percent}%, transparent)`;

// One texture per element, drawn with gradients for this project: blood is fibrous, death is
// ash speckle, knowledge is gold rings, energy is crossed purple and cyan static, fear is a
// pale mist, and a threat with no element gets plain grain.
const TEXTURES: Record<string, (c: string) => string> = {
  blood: (c) =>
    `repeating-linear-gradient(112deg, ${tint(c, 16)} 0 2px, transparent 2px 7px, ${tint(c, 9)} 7px 8px, transparent 8px 15px), repeating-linear-gradient(68deg, ${tint(c, 10)} 0 1px, transparent 1px 11px)`,
  death: (c) =>
    `radial-gradient(${tint(c, 22)} 1px, transparent 1.5px) 0 0 / 7px 7px, radial-gradient(${tint(c, 14)} 1px, transparent 1.5px) 3px 4px / 11px 11px`,
  knowledge: (c) =>
    `repeating-radial-gradient(circle at 50% 45%, ${tint(c, 16)} 0 1px, transparent 1px 14px)`,
  energy: (c) =>
    `repeating-linear-gradient(135deg, ${tint(c, 14)} 0 1px, transparent 1px 9px), repeating-linear-gradient(45deg, ${tint("var(--el-energy-alt)", 10)} 0 1px, transparent 1px 13px)`,
  fear: (c) =>
    `radial-gradient(40% 90% at 70% 40%, ${tint(c, 14)}, transparent 70%), radial-gradient(30% 70% at 92% 80%, ${tint(c, 10)}, transparent 70%)`,
};

const grain = `repeating-linear-gradient(90deg, rgb(255 255 255 / 0.02) 0 1px, transparent 1px 4px)`;

/**
 * The dark ground of a threat portrait, tinted and textured by its element.
 * `elementGround("blood")` starts with the fibrous lines in blood red.
 */
export function elementGround(element?: string | null): string {
  const color = elementColor(element);
  const texture = TEXTURES[element ?? ""]?.(color) ?? grain;
  return `${texture}, radial-gradient(75% 75% at 50% 45%, ${tint(color, 26)}, transparent 75%), linear-gradient(180deg, #121212, #060606)`;
}

/** A small stable number from a text, so one threat always draws the same mark. */
export function textSeed(text: string): number {
  let seed = 7;
  for (const char of text) seed = (seed * 31 + char.charCodeAt(0)) % 9973;
  return seed;
}

interface SigilShape {
  sides: number;
  turn: number;
  spokes: number;
  inner: boolean;
}

/** The mark's geometry: a polygon of 3 to 6 sides, its turn, 0 to 3 spokes, an inner ring or not. */
export function sigilShape(id: string): SigilShape {
  const seed = textSeed(id);
  return {
    sides: 3 + (seed % 4),
    turn: (seed % 7) * 13,
    spokes: Math.floor(seed / 4) % 4,
    inner: seed % 2 === 0,
  };
}

function polygon(sides: number, radius: number, turn: number): string {
  return Array.from({ length: sides }, (_, i) => {
    const angle = ((turn + (360 / sides) * i - 90) * Math.PI) / 180;
    return `${(50 + radius * Math.cos(angle)).toFixed(1)},${(50 + radius * Math.sin(angle)).toFixed(1)}`;
  }).join(" ");
}

function Sigil({ id, color }: { id: string; color: string }) {
  const shape = sigilShape(id);
  return (
    <svg viewBox="0 0 100 100" className="absolute inset-[14%] size-[72%]" aria-hidden="true">
      <g fill="none" stroke={color} strokeWidth="2.2" strokeLinecap="square">
        <circle cx="50" cy="50" r="40" opacity="0.55" />
        <polygon points={polygon(shape.sides, 34, shape.turn)} />
        {shape.inner && <circle cx="50" cy="50" r="11" />}
        {Array.from({ length: shape.spokes }, (_, i) => (
          <line
            key={i}
            x1="50"
            y1="6"
            x2="50"
            y2="30"
            transform={`rotate(${shape.turn + i * (360 / shape.spokes)} 50 50)`}
          />
        ))}
        <path d="M50 42 58 50 50 58 42 50z" opacity="0.8" />
      </g>
    </svg>
  );
}

// Busts drawn for this project, one per class: a blade over the shoulder (combatant), a sight ring
// (specialist), a hood with a mark on the chest (occultist).
const BUST = "M18 100C18 74 32 62 50 62s32 12 32 38z";

function Silhouette({ cls }: { cls: ClassId }) {
  return (
    <svg
      viewBox="0 0 100 100"
      preserveAspectRatio="xMidYMax slice"
      className="absolute inset-0 size-full"
      aria-hidden="true"
    >
      <g stroke="#e9e2d2" strokeOpacity="0.35" strokeWidth="1.5">
        {cls === "combatant" && <path d="M64 96 90 8M58 70h20" strokeWidth="3" />}
        {cls === "specialist" && (
          <g fill="none">
            <circle cx="50" cy="38" r="26" />
            <path d="M50 4v14M50 58v6M16 38h12M72 38h12" />
          </g>
        )}
      </g>
      <g fill="#050404" stroke="var(--p-accent)" strokeWidth="1.2">
        <path d={BUST} />
        {cls === "occultist" ? (
          <path d="M30 60C28 30 38 18 50 18s22 12 20 42c-6 4-34 4-40 0z" />
        ) : (
          <circle cx="50" cy="40" r="15" />
        )}
      </g>
      {cls === "occultist" && (
        <circle cx="50" cy="82" r="6" fill="none" stroke="var(--el-blood)" strokeWidth="1.5" />
      )}
    </svg>
  );
}

const frame = "relative aspect-square overflow-hidden bg-void";

// The two pencil sketches on white paper; inverted, they turn into pale lines on the dark grid
// like the rest. shortcut: ids listed by hand, measure the art if more light ones arrive.
const LIGHT_ART = new Set(["drowned_woman", "energy_disturbed"]);

/** The image itself, or nothing: lazy, decoded off the main thread, filling the square. */
function Art({ src, className }: { src?: string; className?: string }) {
  if (!src) return null;
  return (
    <img
      src={src}
      alt=""
      loading="lazy"
      decoding="async"
      width={512}
      height={512}
      className={cn("absolute inset-0 size-full object-cover", className)}
    />
  );
}

export function ThreatPortrait({
  id,
  element,
  portrait,
  className,
}: {
  id: string;
  element?: string | null;
  portrait?: string;
  className?: string;
}) {
  const color = elementColor(element);
  return (
    <span
      className={cn(frame, "block", className)}
      style={{
        background: elementGround(element),
      }}
    >
      {!portrait && <Sigil id={id} color={color} />}
      <Art
        src={portrait}
        className={cn(LIGHT_ART.has(id) && "opacity-80 invert-[.92] hue-rotate-180")}
      />
    </span>
  );
}

export function AgentPortrait({
  cls,
  portrait,
  className,
}: {
  cls: ClassId;
  portrait?: string;
  className?: string;
}) {
  return (
    <span
      className={cn(frame, "block", className)}
      style={{
        backgroundImage:
          "radial-gradient(80% 70% at 50% 30%, color-mix(in oklab, var(--p-accent) 30%, transparent), transparent 75%)",
      }}
    >
      {!portrait && <Silhouette cls={cls} />}
      <Art src={portrait} />
    </span>
  );
}
