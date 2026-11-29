import type { Problem } from "../api/types";

// Problem.field is a path like "party[0].attributes.strength" (docs/api.md). These helpers let
// each control find the messages that belong next to it.

/** Messages for exactly this field. */
export function messagesAt(problems: Problem[], field: string): string[] {
  return problems.filter((p) => p.field === field).map((p) => p.message);
}

/** Messages for this field or anything inside it ("party[1]" also matches "party[1].weapon"). */
export function messagesUnder(problems: Problem[], prefix: string): string[] {
  return problems
    .filter(
      (p) =>
        p.field === prefix || p.field.startsWith(`${prefix}.`) || p.field.startsWith(`${prefix}[`),
    )
    .map((p) => p.message);
}

export const agentField = (index: number, path?: string) =>
  path ? `party[${index}].${path}` : `party[${index}]`;
