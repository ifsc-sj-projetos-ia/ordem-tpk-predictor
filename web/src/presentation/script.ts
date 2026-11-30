import type { PresentationRole } from "../api/types";

// The one-line limit shown last for each scripted encounter. No ML vocabulary on screen.

export const ROLE_LIMITATIONS: Record<PresentationRole, string> = {
  book_says_balanced_but_deadly: "Sem rituais e poderes, NEX alto rende menos aqui que na mesa.",
  easy: "Sem posicionamento e cobertura: a mesa ainda pode virar o jogo.",
  near_certain_tpk: "Sem fuga nem reações: na mesa o grupo ainda pode recuar.",
};
