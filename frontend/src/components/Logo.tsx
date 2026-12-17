/** Monogramme Ateliers Michel : fenêtre à deux vantaux sur tuile corail-orange. */
export function Logo({ size = 38 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 40 40" aria-hidden style={{ flexShrink: 0 }}>
      <defs>
        <linearGradient id="am-logo-grad" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stopColor="#ff6d42" />
          <stop offset="100%" stopColor="#e84912" />
        </linearGradient>
      </defs>
      <rect width="40" height="40" rx="11" fill="url(#am-logo-grad)" />
      <rect x="10.5" y="8.5" width="19" height="23" rx="2.5" fill="none" stroke="#ffffff" strokeWidth="2.3" />
      <line x1="20" y1="8.5" x2="20" y2="31.5" stroke="#ffffff" strokeWidth="2.2" />
      <line x1="10.5" y1="20" x2="29.5" y2="20" stroke="rgb(255 255 255 / 0.55)" strokeWidth="1.5" />
      <circle cx="17.3" cy="22" r="1.1" fill="#ffffff" />
      <circle cx="22.7" cy="22" r="1.1" fill="#ffffff" />
    </svg>
  )
}
