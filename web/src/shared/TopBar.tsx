import { Moon, Sun } from "lucide-react";
import { useState } from "react";
import { cn } from "./cn";
import { applyTheme, rememberTheme, safeLocalStorage, type Theme } from "./theme";

/** The thin strip over the app: the sigil, the name and the theme switch, nothing else. */
export function TopBar({ mocked }: { mocked: boolean }) {
  return (
    <header className="flex h-12 flex-none items-center gap-3 border-b border-line px-4 lg:px-6">
      <a className="skip-link" href="#calc">
        Pular para o conteúdo
      </a>
      <img src="/apple-touch-icon.png" alt="" width={24} height={24} className="size-6" />
      <h1 className="flex min-w-0 items-baseline gap-3 font-text text-small leading-none tracking-normal whitespace-nowrap">
        <span className="font-black tracking-[0.16em] uppercase">Ordem · TPK</span>
        <span className="truncate font-normal text-muted max-sm:hidden">
          previsão de TPK em Ordem Paranormal
        </span>
      </h1>
      {mocked && (
        <span className="rounded-sm border border-dashed border-line-strong px-2 py-1 text-label leading-none whitespace-nowrap text-muted">
          dados de exemplo
        </span>
      )}
      <ThemeToggle className="ml-auto size-11 lg:size-9" />
    </header>
  );
}

export const iconButton =
  "inline-grid size-11 flex-none cursor-pointer place-items-center rounded-[var(--r-btn)] border border-line-strong bg-transparent text-ink transition-colors duration-150 hover:bg-ink/8 active:translate-y-px active:scale-[.985]";

function ThemeToggle({ className }: { className?: string }) {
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
