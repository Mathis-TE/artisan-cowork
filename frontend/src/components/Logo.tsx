/** Monogramme : une fenêtre à deux vantaux (le métier) sur fond chêne. */
export function Logo({ size = 36 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 40 40" aria-hidden>
      <rect width="40" height="40" rx="9" fill="#9a5a22" />
      <rect x="10" y="8" width="20" height="24" rx="1.5" fill="none" stroke="#fbf9f6" strokeWidth="2.4" />
      <line x1="20" y1="8" x2="20" y2="32" stroke="#fbf9f6" strokeWidth="2.4" />
      <line x1="10" y1="20" x2="30" y2="20" stroke="#dda56c" strokeWidth="1.6" />
      <circle cx="17.2" cy="21.8" r="1" fill="#dda56c" />
      <circle cx="22.8" cy="21.8" r="1" fill="#dda56c" />
    </svg>
  )
}
