import { Moon, Sun } from "lucide-react";
import { useState } from "react";
import { createPortal } from "react-dom";
import { NavLink } from "react-router";
import { cn } from "./cn";
import { applyTheme, rememberTheme, safeLocalStorage, type Theme } from "./theme";

interface TopBarProps {
  mocked: boolean;
}

// The presentation is for a projector, so a phone's bar leaves it out to fit the other two.
const LINKS = [
  { to: "/", label: "Calculadora", phone: true },
  { to: "/modelo", label: "Modelo", phone: true },
  { to: "/apresentacao", label: "Apresentação", phone: false },
];

/**
 * The bar fills the page's static `header.nav` (a portal), so the page is exactly header.nav and
 * main with no wrapper div around them; without that header it renders its own.
 */
export function TopBar(props: TopBarProps) {
  const header = document.querySelector("body > header.nav");
  if (header) return createPortal(<TopBarContent {...props} />, header);
  return (
    <header className="nav">
      <TopBarContent {...props} />
    </header>
  );
}

function TopBarContent({ mocked }: TopBarProps) {
  return (
    <div className="wrap flex h-full items-center gap-2 sm:gap-6">
      <a className="skip-link" href="#top">
        Pular para o conteúdo
      </a>
      <NavLink
        className="nav__logo gap-3 text-lg tracking-normal"
        to="/"
        aria-label="Ordem · TPK, calculadora"
      >
        <img src="/apple-touch-icon.png" alt="" width={32} height={32} className="size-8" />
        <span className="max-sm:hidden">Ordem · TPK</span>
      </NavLink>
      <nav className="ml-auto flex items-center sm:gap-1" aria-label="Telas">
        {LINKS.map((link) => (
          <NavLink
            key={link.to}
            to={link.to}
            end
            className={cn(
              "nav__link h-11 max-sm:px-1.5 max-sm:text-label max-sm:before:inset-x-1.5 max-sm:aria-[current=page]:after:inset-x-1.5",
              !link.phone && "max-sm:hidden",
            )}
          >
            {link.label}
          </NavLink>
        ))}
      </nav>
      {mocked && (
        <span className="whitespace-nowrap rounded-sm border border-dashed border-line-strong px-2 py-1.5 text-label leading-none text-muted max-lg:hidden">
          dados de exemplo
        </span>
      )}
      <ThemeToggle />
    </div>
  );
}

export const iconButton =
  "inline-grid size-11 flex-none cursor-pointer place-items-center rounded-[var(--r-btn)] border border-line-strong bg-transparent text-ink transition-colors duration-150 hover:bg-ink/8 active:translate-y-px active:scale-[.985]";

function ThemeToggle() {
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
      className={cn(iconButton)}
      onClick={toggle}
      aria-label={next === "light" ? "Usar tema claro" : "Usar tema escuro"}
      aria-pressed={theme === "light"}
    >
      <Icon className="size-[18px]" strokeWidth={1.5} aria-hidden="true" />
    </button>
  );
}
