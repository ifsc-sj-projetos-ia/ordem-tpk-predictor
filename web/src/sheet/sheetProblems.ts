import type { AttributeId, Problem } from "../api/types";
import { agentField, messagesAt } from "../calculator/problems";
import { ATTRIBUTES } from "../shared/labels";

export interface AttributeProblems {
  byAttribute: Partial<Record<AttributeId, string[]>>;
  /** Messages about the whole set (the point total, how many zeros...). */
  general: string[];
}

/**
 * Sorts an agent's attribute problems onto the circles they are about. The real server reports
 * them on `party[i].attributes`, the mock on `party[i].attributes.<id>`; a whole-set message
 * that names exactly one attribute ("Força 6 está fora ...") still goes to that circle.
 * `attributeProblems(problems, 0).byAttribute.strength` -> `["Força 6 está fora ..."]`
 */
export function attributeProblems(problems: Problem[], index: number): AttributeProblems {
  const byAttribute: Partial<Record<AttributeId, string[]>> = {};
  const general: string[] = [];
  for (const attribute of ATTRIBUTES) {
    const exact = messagesAt(problems, agentField(index, `attributes.${attribute.id}`));
    if (exact.length) byAttribute[attribute.id] = exact;
  }
  for (const message of messagesAt(problems, agentField(index, "attributes"))) {
    const named = ATTRIBUTES.filter((a) => message.includes(a.label));
    const id = named.length === 1 ? named[0]?.id : undefined;
    if (!id) {
      general.push(message);
      continue;
    }
    byAttribute[id] = [...(byAttribute[id] ?? []), message];
  }
  return { byAttribute, general };
}
