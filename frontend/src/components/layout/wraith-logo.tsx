/** Four cells of a payoff board: one is marked. */
export function WraithLogo({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 26 26" fill="none" className={className} aria-hidden>
      <rect x="1" y="1" width="11" height="11" rx="2" stroke="var(--player-a)" strokeWidth="1.5" />
      <rect x="14" y="1" width="11" height="11" rx="2" fill="var(--player-a)" />
      <rect x="1" y="14" width="11" height="11" rx="2" stroke="var(--player-b)" strokeWidth="1.5" />
      <rect x="14" y="14" width="11" height="11" rx="2" stroke="var(--player-b)" strokeWidth="1.5" />
    </svg>
  );
}
