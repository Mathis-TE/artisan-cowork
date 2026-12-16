/** Monogramme : une fenêtre à deux vantaux (le métier) sur l’orange du site. */
export function Logo({ size = 36 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 40 40" aria-hidden>
      <rect width="40" height="40" rx="9" fill="#f26100" />
      <rect x="10" y="8" width="20" height="24" rx="1.5" fill="none" stroke="#ffffff" strokeWidth="2.4" />
      <line x1="20" y1="8" x2="20" y2="32" stroke="#ffffff" strokeWidth="2.4" />
      <line x1="10" y1="20" x2="30" y2="20" stroke="#222221" strokeWidth="1.6" />
      <circle cx="17.2" cy="21.8" r="1" fill="#222221" />
      <circle cx="22.8" cy="21.8" r="1" fill="#222221" />
    </svg>
  )
}
