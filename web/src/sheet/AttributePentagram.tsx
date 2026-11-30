import { Minus, Plus } from "lucide-react";
import { useState, type KeyboardEvent, type ReactNode } from "react";
import type { AttributeId } from "../api/types";
import { cn } from "../shared/cn";
import { ATTRIBUTES } from "../shared/labels";
import { FieldErrors } from "../shared/ui";

// The hard range the server checks first (configs/rules.yaml attributes.max_value, p. 26);
// totals, zeros and the creation cap come back as server problems instead.
const MIN_VALUE = 0;
const MAX_VALUE = 5;

// Clockwise from the top, as on the paper sheet: AGI, INT, VIG, PRE, FOR.
const SLOTS: AttributeId[] = ["agility", "intellect", "vigor", "presence", "strength"];
const RADIUS = 37; // % of the square, from the centre to each circle's centre

function slotPosition(slot: number) {
  const angle = -Math.PI / 2 + (slot * 2 * Math.PI) / SLOTS.length;
  return { left: `${50 + RADIUS * Math.cos(angle)}%`, top: `${50 + RADIUS * Math.sin(angle)}%` };
}

const STEP_KEYS: Record<string, number> = {
  ArrowUp: 1,
  ArrowRight: 1,
  ArrowDown: -1,
  ArrowLeft: -1,
};

interface AttributePentagramProps {
  values: Record<AttributeId, number>;
  onChange: (id: AttributeId, value: number) => void;
  /** Server messages per attribute; a circle with any is outlined in red. */
  problems: Partial<Record<AttributeId, string[]>>;
}

/** Five attribute circles on a pentagon around the sigil; each is a spinbutton (arrow keys). */
export function AttributePentagram({ values, onChange, problems }: AttributePentagramProps) {
  const [active, setActive] = useState<AttributeId | null>(null);
  const step = (id: AttributeId, delta: number) => {
    const next = values[id] + delta;
    if (next >= MIN_VALUE && next <= MAX_VALUE) onChange(id, next);
  };
  const onKey = (id: AttributeId) => (event: KeyboardEvent) => {
    const delta = STEP_KEYS[event.key];
    if (delta === undefined) return;
    event.preventDefault();
    step(id, delta);
  };
  const flagged = ATTRIBUTES.filter((a) => (problems[a.id] ?? []).length > 0);

  return (
    <fieldset className="m-0 grid min-w-0 justify-items-center gap-3 border-0 p-0">
      <legend className="sr-only">Atributos</legend>
      <div className="relative mb-8 aspect-square w-full max-w-[340px]">
        <img
          src="/sigil.png"
          alt=""
          className="pointer-events-none absolute inset-[18%] size-[64%] opacity-70 mix-blend-screen select-none"
        />
        {SLOTS.map((id, slot) => {
          const attribute = ATTRIBUTES.find((a) => a.id === id)!;
          const invalid = (problems[id] ?? []).length > 0;
          return (
            <div
              key={id}
              className="absolute grid -translate-x-1/2 -translate-y-1/2 justify-items-center"
              style={slotPosition(slot)}
            >
              <div
                role="spinbutton"
                tabIndex={0}
                aria-label={attribute.label}
                aria-valuenow={values[id]}
                aria-valuemin={MIN_VALUE}
                aria-valuemax={MAX_VALUE}
                aria-invalid={invalid || undefined}
                aria-describedby={invalid ? `attribute-problems-${id}` : undefined}
                onKeyDown={onKey(id)}
                onFocus={() => setActive(id)}
                onClick={() => setActive(id)}
                className={cn(
                  "grid size-[clamp(64px,22vw,84px)] cursor-pointer place-content-center justify-items-center rounded-full border-2 bg-bg text-center transition-colors duration-150 hover:border-ink",
                  invalid ? "border-danger" : active === id ? "border-ink" : "border-line-strong",
                )}
              >
                <span className="font-display text-[clamp(26px,8vw,34px)] leading-none font-bold">
                  {values[id]}
                </span>
                <span className="text-[9px] leading-tight tracking-[0.08em] text-muted uppercase">
                  {attribute.label}
                </span>
                <span className="text-label leading-none font-bold">{attribute.short}</span>
              </div>
              {active === id && (
                <span className="mt-1 inline-flex rounded-sm border border-line-strong bg-bg">
                  <StepButton
                    label={`Diminuir ${attribute.label}`}
                    disabled={values[id] <= MIN_VALUE}
                    onClick={() => step(id, -1)}
                  >
                    <Minus className="size-3.5" aria-hidden="true" />
                  </StepButton>
                  <StepButton
                    label={`Aumentar ${attribute.label}`}
                    disabled={values[id] >= MAX_VALUE}
                    onClick={() => step(id, 1)}
                  >
                    <Plus className="size-3.5" aria-hidden="true" />
                  </StepButton>
                </span>
              )}
            </div>
          );
        })}
      </div>
      <div className="grid w-full gap-1" aria-live="polite">
        {flagged.map(({ id, short }) => (
          <div key={id} id={`attribute-problems-${id}`} className="flex items-baseline gap-2">
            <span className="text-small font-bold text-danger">{short}</span>
            <div className="grid gap-1">
              <FieldErrors messages={problems[id] ?? []} />
            </div>
          </div>
        ))}
      </div>
    </fieldset>
  );
}

// Out of the tab order and never takes focus: the circle keeps it, so the arrow keys still
// work after a click on − or +.
function StepButton(props: {
  label: string;
  disabled: boolean;
  onClick: () => void;
  children: ReactNode;
}) {
  return (
    <button
      type="button"
      tabIndex={-1}
      onMouseDown={(event) => event.preventDefault()}
      aria-label={props.label}
      disabled={props.disabled}
      onClick={props.onClick}
      className="grid size-8 cursor-pointer place-items-center bg-transparent text-ink hover:enabled:bg-ink/10 disabled:cursor-default disabled:text-ink/30 max-sm:size-10"
    >
      {props.children}
    </button>
  );
}
