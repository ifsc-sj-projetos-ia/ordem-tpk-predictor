import type { ReactNode } from "react";
import { flushSync } from "react-dom";
import { createRoot } from "react-dom/client";
import "./shared/theme.css";
import "./shared/app.css";

/**
 * Renders synchronously, so the hero is in the DOM before DOMContentLoaded: the kit's motion.js
 * (loaded after this bundle) looks for `.hero[data-enter]` once, at that moment.
 */
export function mount(app: ReactNode): void {
  const container = document.getElementById("root");
  if (!container) throw new Error('mount: no #root element; expected <div id="root"> in the page');
  const root = createRoot(container);
  flushSync(() => root.render(app));
}
