/**
 * Bespoke, Retina-crisp multi-color illustrated SVG icon tiles for each waste material.
 * Zero external requests, instant load, cohesive pastel eco-modern style.
 */

export function MaterialIcon({ material, className = "h-16 w-16" }) {
  switch (material) {
    case "plastic":
      return (
        <svg viewBox="0 0 80 80" className={className} aria-hidden="true">
          <defs>
            <linearGradient id="pl-bg" x1="0" y1="0" x2="1" y2="1">
              <stop offset="0%" stopColor="#e0f2fe" />
              <stop offset="100%" stopColor="#bae6fd" />
            </linearGradient>
            <linearGradient id="pl-bottle" x1="0" y1="0" x2="1" y2="1">
              <stop offset="0%" stopColor="#38bdf8" />
              <stop offset="100%" stopColor="#0284c7" />
            </linearGradient>
          </defs>
          <rect width="80" height="80" rx="22" fill="url(#pl-bg)" />
          {/* Bottle cap */}
          <rect x="33" y="13" width="14" height="7" rx="2.5" fill="#0369a1" />
          {/* Bottle neck */}
          <path d="M35 20h10l3 8H32l3-8z" fill="#7dd3fc" />
          {/* Bottle body */}
          <rect x="26" y="27" width="28" height="39" rx="9" fill="url(#pl-bottle)" />
          {/* Label band */}
          <rect x="26" y="40" width="28" height="12" fill="#e0f2fe" opacity="0.88" />
          {/* Tiny wave / recycle line */}
          <path d="M33 46c2-3 5-3 7 0s5 3 7 0" fill="none" stroke="#0284c7" strokeWidth="2.4" strokeLinecap="round" />
          {/* Gloss highlight */}
          <rect x="30" y="31" width="4" height="28" rx="2" fill="#ffffff" opacity="0.45" />
          {/* Sparkle */}
          <circle cx="59" cy="24" r="3" fill="#0ea5e9" opacity="0.65" />
        </svg>
      );

    case "paper":
      return (
        <svg viewBox="0 0 80 80" className={className} aria-hidden="true">
          <defs>
            <linearGradient id="pa-bg" x1="0" y1="0" x2="1" y2="1">
              <stop offset="0%" stopColor="#fef3c7" />
              <stop offset="100%" stopColor="#fde68a" />
            </linearGradient>
            <linearGradient id="pa-box" x1="0" y1="0" x2="1" y2="1">
              <stop offset="0%" stopColor="#d99b52" />
              <stop offset="100%" stopColor="#b0712e" />
            </linearGradient>
          </defs>
          <rect width="80" height="80" rx="22" fill="url(#pa-bg)" />
          {/* Back paper sheet */}
          <rect x="20" y="15" width="30" height="36" rx="4" transform="rotate(-7 35 33)" fill="#ffffff" stroke="#e5e7eb" strokeWidth="1.5" />
          <line x1="25" y1="24" x2="42" y2="22" stroke="#cbd5e1" strokeWidth="2.2" strokeLinecap="round" />
          <line x1="26" y1="30" x2="43" y2="28" stroke="#cbd5e1" strokeWidth="2.2" strokeLinecap="round" />
          {/* Kraft cardboard box */}
          <rect x="22" y="32" width="40" height="32" rx="6" fill="url(#pa-box)" />
          {/* Top flaps */}
          <path d="M22 36l20-6 20 6v6H22v-6z" fill="#e6b172" />
          {/* Tape strip */}
          <rect x="38" y="30" width="8" height="34" fill="#fef3c7" opacity="0.65" />
          {/* Subtle box line */}
          <line x1="28" y1="54" x2="36" y2="54" stroke="#7c4a15" strokeWidth="2.2" strokeLinecap="round" opacity="0.5" />
        </svg>
      );

    case "metal":
      return (
        <svg viewBox="0 0 80 80" className={className} aria-hidden="true">
          <defs>
            <linearGradient id="me-bg" x1="0" y1="0" x2="1" y2="1">
              <stop offset="0%" stopColor="#f1f5f9" />
              <stop offset="100%" stopColor="#cbd5e1" />
            </linearGradient>
            <linearGradient id="me-can" x1="0" y1="0" x2="1" y2="0">
              <stop offset="0%" stopColor="#64748b" />
              <stop offset="35%" stopColor="#e2e8f0" />
              <stop offset="65%" stopColor="#94a3b8" />
              <stop offset="100%" stopColor="#475569" />
            </linearGradient>
          </defs>
          <rect width="80" height="80" rx="22" fill="url(#me-bg)" />
          {/* Main aluminum can */}
          <rect x="20" y="21" width="28" height="43" rx="6" fill="url(#me-can)" />
          <ellipse cx="34" cy="22" rx="14" ry="4" fill="#e2e8f0" stroke="#94a3b8" strokeWidth="1.2" />
          <ellipse cx="34" cy="22" rx="5" ry="1.6" fill="#64748b" />
          {/* Accent stripe */}
          <rect x="20" y="36" width="28" height="11" fill="#0ea5e9" opacity="0.72" />
          {/* Small foil tin / lid */}
          <rect x="47" y="42" width="18" height="22" rx="4" fill="url(#me-can)" />
          <ellipse cx="56" cy="43" rx="9" ry="2.8" fill="#f8fafc" stroke="#94a3b8" strokeWidth="1" />
          {/* Sparkle */}
          <path d="M58 20l2 5 5 2-5 2-2 5-2-5-5-2 5-2z" fill="#64748b" opacity="0.55" />
        </svg>
      );

    case "glass":
      return (
        <svg viewBox="0 0 80 80" className={className} aria-hidden="true">
          <defs>
            <linearGradient id="gl-bg" x1="0" y1="0" x2="1" y2="1">
              <stop offset="0%" stopColor="#ccfbf1" />
              <stop offset="100%" stopColor="#99f6e4" />
            </linearGradient>
            <linearGradient id="gl-body" x1="0" y1="0" x2="1" y2="1">
              <stop offset="0%" stopColor="#2dd4bf" />
              <stop offset="100%" stopColor="#0f766e" />
            </linearGradient>
          </defs>
          <rect width="80" height="80" rx="22" fill="url(#gl-bg)" />
          {/* Tall glass bottle */}
          <rect x="24" y="13" width="10" height="14" rx="2" fill="#0d9488" />
          <path d="M24 26h10l7 11v24a6 6 0 0 1-6 6H23a6 6 0 0 1-6-6V37l7-11z" fill="url(#gl-body)" />
          <rect x="21" y="40" width="3.5" height="19" rx="1.7" fill="#ffffff" opacity="0.55" />
          {/* Glass jar */}
          <rect x="44" y="34" width="22" height="5" rx="2" fill="#64748b" />
          <rect x="42" y="38" width="26" height="28" rx="7" fill="#5eead4" stroke="#0f766e" strokeWidth="1.5" opacity="0.92" />
          <rect x="46" y="43" width="3" height="17" rx="1.5" fill="#ffffff" opacity="0.7" />
          {/* Glint */}
          <circle cx="52" cy="21" r="2.8" fill="#0d9488" opacity="0.55" />
        </svg>
      );

    case "organic":
      return (
        <svg viewBox="0 0 80 80" className={className} aria-hidden="true">
          <defs>
            <linearGradient id="or-bg" x1="0" y1="0" x2="1" y2="1">
              <stop offset="0%" stopColor="#d1fae5" />
              <stop offset="100%" stopColor="#a7f3d0" />
            </linearGradient>
            <linearGradient id="or-bowl" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#059669" />
              <stop offset="100%" stopColor="#064e3b" />
            </linearGradient>
          </defs>
          <rect width="80" height="80" rx="22" fill="url(#or-bg)" />
          {/* Stem & sprouting leaves */}
          <path d="M40 43V27" stroke="#047857" strokeWidth="3.5" strokeLinecap="round" />
          <path d="M40 28c-9-11-20-6-18 4 8 2 16 1 18-4z" fill="#10b981" />
          <path d="M40 26c9-12 20-7 18 4-8 2-16 1-18-4z" fill="#34d399" />
          {/* Rich compost soil mound */}
          <ellipse cx="40" cy="44" rx="22" ry="7" fill="#78350f" opacity="0.88" />
          {/* Organic compost bowl */}
          <path d="M18 44h44c-2 15-11 22-22 22S20 59 18 44z" fill="url(#or-bowl)" />
          {/* Tiny apple/carrot peek */}
          <circle cx="28" cy="41" r="5" fill="#fb7185" />
          <circle cx="52" cy="41" r="4.5" fill="#fb923c" />
        </svg>
      );

    case "electronic":
    default:
      return (
        <svg viewBox="0 0 80 80" className={className} aria-hidden="true">
          <defs>
            <linearGradient id="ew-bg" x1="0" y1="0" x2="1" y2="1">
              <stop offset="0%" stopColor="#ffedd5" />
              <stop offset="100%" stopColor="#fecaca" />
            </linearGradient>
            <linearGradient id="ew-bat" x1="0" y1="0" x2="1" y2="1">
              <stop offset="0%" stopColor="#f59e0b" />
              <stop offset="100%" stopColor="#ea580c" />
            </linearGradient>
          </defs>
          <rect width="80" height="80" rx="22" fill="url(#ew-bg)" />
          {/* Battery terminal */}
          <rect x="26" y="16" width="12" height="5" rx="2" fill="#475569" />
          {/* Battery body */}
          <rect x="18" y="21" width="28" height="44" rx="7" fill="url(#ew-bat)" />
          <rect x="22" y="25" width="20" height="36" rx="4" fill="#1e293b" opacity="0.16" />
          {/* Lightning bolt */}
          <path d="M35 28l-9 16h7l-2 13 9-16h-7l2-13z" fill="#fef08a" />
          {/* Mini bulb / chip beside it */}
          <circle cx="56" cy="36" r="10" fill="#fef9c3" stroke="#d97706" strokeWidth="2" />
          <rect x="52" y="45" width="8" height="7" rx="2" fill="#64748b" />
          <path d="M56 52v8c0 3-4 4-8 4" fill="none" stroke="#334155" strokeWidth="2.8" strokeLinecap="round" />
        </svg>
      );
  }
}
