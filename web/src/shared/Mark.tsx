// An original sigil-like mark: a diamond, a ring and a stroke through it. Drawn for this
// project; it does not copy the Ordem logo or the rulebook's sigils.
export function Mark({ className }: { className?: string }) {
  return (
    <svg className={className} viewBox="0 0 24 24" aria-hidden="true">
      <path
        d="M12 1.5 22.5 12 12 22.5 1.5 12z"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.6"
      />
      <circle cx="12" cy="12" r="3.6" fill="none" stroke="currentColor" strokeWidth="1.6" />
      <path d="M12 5v3.2M12 15.8V19" stroke="currentColor" strokeWidth="1.6" />
    </svg>
  );
}
