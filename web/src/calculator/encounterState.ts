import type { AgentSheet, ThreatPick } from "../api/types";

export interface EncounterState {
  party: AgentSheet[];
  threats: ThreatPick[];
}

export type EncounterAction =
  | { type: "load"; party: AgentSheet[]; threats: ThreatPick[] }
  | { type: "add_agent"; agent: AgentSheet }
  | { type: "remove_agent"; index: number }
  | { type: "replace_agent"; index: number; agent: AgentSheet }
  | { type: "replace_party"; party: AgentSheet[] }
  | { type: "set_threat_count"; id: string; count: number };

export const EMPTY_ENCOUNTER: EncounterState = { party: [], threats: [] };

export function encounterReducer(state: EncounterState, action: EncounterAction): EncounterState {
  switch (action.type) {
    case "load":
      return { party: action.party, threats: action.threats };
    case "add_agent":
      return { ...state, party: [...state.party, action.agent] };
    case "remove_agent":
      return { ...state, party: state.party.filter((_, i) => i !== action.index) };
    case "replace_agent":
      return {
        ...state,
        party: state.party.map((agent, i) => (i === action.index ? action.agent : agent)),
      };
    case "replace_party":
      return { ...state, party: action.party };
    case "set_threat_count":
      return { ...state, threats: withThreatCount(state.threats, action.id, action.count) };
  }
}

/** Threat picks with one id set to a count; zero removes it, order of first pick is kept. */
export function withThreatCount(threats: ThreatPick[], id: string, count: number): ThreatPick[] {
  if (count <= 0) return threats.filter((pick) => pick.id !== id);
  if (!threats.some((pick) => pick.id === id)) return [...threats, { id, count }];
  return threats.map((pick) => (pick.id === id ? { id, count } : pick));
}

export function threatTotal(threats: ThreatPick[]): number {
  return threats.reduce((sum, pick) => sum + pick.count, 0);
}

/** The NEX every agent shares, or null for a mixed party. */
export function sharedNex(party: AgentSheet[]): number | null {
  const first = party[0];
  if (!first) return null;
  return party.every((agent) => agent.nex === first.nex) ? first.nex : null;
}

/** "Agente N" with the first N not taken, so a new card never repeats a name. */
export function nextAgentName(party: AgentSheet[]): string {
  const taken = new Set(party.map((agent) => agent.name));
  let n = party.length + 1;
  for (let i = 1; i <= party.length + 1; i++) {
    if (!taken.has(`Agente ${i}`)) {
      n = i;
      break;
    }
  }
  return `Agente ${n}`;
}
