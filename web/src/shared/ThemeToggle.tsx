import { Moon, Sun } from "lucide-react";
import { useState } from "react";
import { cn } from "./cn";
import { applyTheme, rememberTheme, safeLocalStorage, type Theme } from "./theme";

export const iconButton =
  "inline-grid size-11 flex-none cursor-pointer place-items-center rounded-[var(--r-btn)] border border-line-strong bg-transparent text-ink transition-colors duration-150 hover:bg-ink/8 active:translate-y-px active:scale-[.985]";

export function ThemeToggle({ className }: { className?: string }) {
  const [theme, setTheme] = useState<Theme>(() =>
    document.documentElement.dataset.theme === "light" ? "light" : "dark",
  );
  const next: Theme = theme === "dark" ? "light" : "dark";
  const toggle = () => {
    applyTheme(document.documentElement, next);
    rememberTheme(safeLocalStorage(), next);
    setTheme(next);
  };
  const Icon = theme === "dark" ? Sun : Moon;
  return (
    <button
      type="button"
      className={cn(iconButton, className)}
      onClick={toggle}
      aria-label={next === "light" ? "Usar tema claro" : "Usar tema escuro"}
      title={next === "light" ? "Tema claro" : "Tema escuro"}
      aria-pressed={theme === "light"}
    >
      <Icon className="size-[18px]" strokeWidth={1.5} aria-hidden="true" />
    </button>
  );
}
