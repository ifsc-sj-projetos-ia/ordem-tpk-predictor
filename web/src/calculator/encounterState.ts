import type { AgentSheet, Surprise, ThreatPick } from "../api/types";
import { DEFAULT_GM_STYLE, type GmStyle } from "./GmLevel";

export interface EncounterState {
  party: AgentSheet[];
  threats: ThreatPick[];
  party_tactics: number;
  gm_tactics: number;
  gm_mercy: number;
  surprise: Surprise;
}

export type EncounterAction =
  | {
      type: "load";
      party: AgentSheet[];
      threats: ThreatPick[];
      party_tactics?: number;
      gm_tactics?: number;
      gm_mercy?: number;
      surprise?: Surprise;
    }
  | { type: "set_tactics"; tactics: number }
  | { type: "set_gm_style"; style: GmStyle }
  | { type: "set_surprise"; surprise: Surprise }
  | { type: "add_agent"; agent: AgentSheet }
  | { type: "remove_agent"; index: number }
  | { type: "replace_agent"; index: number; agent: AgentSheet }
  | { type: "replace_party"; party: AgentSheet[] }
  | { type: "step_threat"; id: string; delta: 1 | -1; max: number };

// "Atentos", the API's default play level for the agents.
export const DEFAULT_TACTICS = 5;

export const EMPTY_ENCOUNTER: EncounterState = {
  party: [],
  threats: [],
  party_tactics: DEFAULT_TACTICS,
  ...DEFAULT_GM_STYLE,
  surprise: "none",
};

export function encounterReducer(state: EncounterState, action: EncounterAction): EncounterState {
  switch (action.type) {
    case "load":
      // a drawn or remembered fight keeps the table's play levels and surprise unless it carries
      // its own
      return {
        party: action.party,
        threats: action.threats,
        party_tactics: action.party_tactics ?? state.party_tactics,
        gm_tactics: action.gm_tactics ?? state.gm_tactics,
        gm_mercy: action.gm_mercy ?? state.gm_mercy,
        surprise: action.surprise ?? state.surprise,
      };
    case "set_tactics":
      return { ...state, party_tactics: action.tactics };
    case "set_gm_style":
      return { ...state, ...action.style };
    case "set_surprise":
      return { ...state, surprise: action.surprise };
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
    case "step_threat":
      return { ...state, threats: stepThreat(state.threats, action.id, action.delta, action.max) };
  }
}

/** Threat picks with one id set to a count; zero removes it, order of first pick is kept. */
export function withThreatCount(threats: ThreatPick[], id: string, count: number): ThreatPick[] {
  if (count <= 0) return threats.filter((pick) => pick.id !== id);
  if (!threats.some((pick) => pick.id === id)) return [...threats, { id, count }];
  return threats.map((pick) => (pick.id === id ? { id, count } : pick));
}

/**
 * One more (delta 1) or one fewer (delta -1) of a threat, never past `max` threats in all and
 * never below zero. `stepThreat([], "a", 1, 12)` is `[{ id: "a", count: 1 }]`.
 */
export function stepThreat(
  threats: ThreatPick[],
  id: string,
  delta: 1 | -1,
  max: number,
): ThreatPick[] {
  if (delta > 0 && threatTotal(threats) >= max) return threats;
  const count = threats.find((pick) => pick.id === id)?.count ?? 0;
  if (count + delta < 0) return threats;
  return withThreatCount(threats, id, count + delta);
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
