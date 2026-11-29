import { useState } from "react";
import { createPortal } from "react-dom";
import { Mark } from "./Mark";
import { applyTheme, rememberTheme, safeLocalStorage, type Theme } from "./theme";

type Screen = "calculator" | "presentation";

interface TopBarProps {
  screen: Screen;
  mocked: boolean;
}

const LINKS: Array<{ screen: Screen; href: string; label: string }> = [
  { screen: "calculator", href: "/", label: "Calculadora" },
  { screen: "presentation", href: "/apresentacao/", label: "Apresentação" },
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

function TopBarContent({ screen, mocked }: TopBarProps) {
  return (
    <div className="wrap topbar">
      <a className="skip-link" href="#top">
        Pular para o conteúdo
      </a>
      <a className="nav__logo" href="/" aria-label="Ordem · TPK, calculadora">
        <Mark className="topbar__mark" />
        <span>Ordem · TPK</span>
      </a>
      <nav className="topbar__links" aria-label="Telas">
        {LINKS.map((link) => (
          <a
            key={link.screen}
            className="nav__link"
            href={link.href}
            aria-current={link.screen === screen ? "page" : undefined}
          >
            {link.label}
          </a>
        ))}
      </nav>
      {mocked && <span className="topbar__badge">dados de exemplo</span>}
      <ThemeToggle />
    </div>
  );
}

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
  return (
    <button
      type="button"
      className="icon-btn"
      onClick={toggle}
      aria-label={next === "light" ? "Usar tema claro" : "Usar tema escuro"}
      aria-pressed={theme === "light"}
    >
      {theme === "dark" ? <SunIcon /> : <MoonIcon />}
    </button>
  );
}

function SunIcon() {
  return (
    <svg viewBox="0 0 18 18" aria-hidden="true">
      <circle cx="9" cy="9" r="3.5" fill="none" stroke="currentColor" strokeWidth="1.5" />
      <path
        d="M9 1.5v2M9 14.5v2M1.5 9h2M14.5 9h2M3.7 3.7l1.4 1.4M12.9 12.9l1.4 1.4M3.7 14.3l1.4-1.4M12.9 5.1l1.4-1.4"
        stroke="currentColor"
        strokeWidth="1.5"
        strokeLinecap="round"
      />
    </svg>
  );
}

function MoonIcon() {
  return (
    <svg viewBox="0 0 18 18" aria-hidden="true">
      <path
        d="M14.5 11.2A6 6 0 0 1 6.8 3.5a6 6 0 1 0 7.7 7.7z"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.5"
        strokeLinejoin="round"
      />
    </svg>
  );
}
