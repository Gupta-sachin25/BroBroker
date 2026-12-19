// Hand-drawn house & real-estate doodles (stroke #2B1D0E, amber & white fills).
export function LogoMark({ className = "h-8 w-8" }: { className?: string }) {
  return (
    <svg viewBox="0 0 40 40" className={className} fill="none" aria-hidden>
      <defs>
        <linearGradient id="bb-logo-tile" x1="0" y1="0" x2="40" y2="40" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#FACC89" />
          <stop offset="100%" stopColor="#F59E0B" />
        </linearGradient>
      </defs>
      <rect width="40" height="40" rx="10" fill="url(#bb-logo-tile)" />
      <rect x="21" y="10" width="11" height="22" rx="2" fill="#1E2A4A" />
      <rect x="23.5" y="13.5" width="2.2" height="2.2" rx="0.5" fill="#FACC89" />
      <rect x="27.2" y="13.5" width="2.2" height="2.2" rx="0.5" fill="#FACC89" />
      <path d="M7.5 21.5L16.5 13L25.5 21.5V32H7.5V21.5Z" fill="#1E2A4A" stroke="#FACC89" strokeWidth="1.4" strokeLinejoin="round" />
      <rect x="14" y="25" width="5" height="7" rx="1" fill="#FACC89" />
      <path d="M32 7L33 9.7L35.7 10.7L33 11.7L32 14.4L31 11.7L28.3 10.7L31 9.7Z" fill="#FFFFFF" />
    </svg>
  );
}

export function HeroSkyline({ className = "w-full h-full" }: { className?: string }) {
  return (
    <svg viewBox="0 0 640 320" className={className} fill="none" role="img" aria-label="Hand-drawn skyline illustration with apartment towers, sun, trees and AI sparkle">
      {/* Sun */}
      <circle cx="510" cy="78" r="38" fill="#FEF3C7" stroke="#2B1D0E" strokeWidth="1.8" strokeDasharray="6 4" />
      <circle cx="510" cy="78" r="24" fill="#F59E0B" />
      {/* Soft clouds */}
      <path d="M72 82C72 70 84 62 96 66C104 56 122 58 128 70C140 70 146 80 140 88H78C74 88 72 85 72 82Z" fill="#FFFDF8" stroke="#2B1D0E" strokeWidth="1.6" strokeLinejoin="round" />
      <path d="M300 58C300 50 310 45 318 48C324 41 336 42 340 50C348 51 352 57 348 63H305C302 63 300 61 300 58Z" fill="#FFFDF8" stroke="#2B1D0E" strokeWidth="1.5" strokeLinejoin="round" />
      {/* Back towers */}
      <rect x="64" y="152" width="70" height="128" rx="4" fill="#FCE9CF" stroke="#2B1D0E" strokeWidth="1.8" />
      <rect x="148" y="114" width="84" height="166" rx="5" fill="#FFFDF8" stroke="#2B1D0E" strokeWidth="1.8" />
      <rect x="246" y="80" width="96" height="200" rx="6" fill="#FACC89" stroke="#2B1D0E" strokeWidth="2" />
      <rect x="358" y="128" width="76" height="152" rx="5" fill="#FFFDF8" stroke="#2B1D0E" strokeWidth="1.8" />
      <rect x="448" y="160" width="88" height="120" rx="4" fill="#FCE9CF" stroke="#2B1D0E" strokeWidth="1.8" />
      {/* House in foreground */}
      <path d="M112 222L152 192L192 222V280H112V222Z" fill="#FFFDF8" stroke="#2B1D0E" strokeWidth="2" strokeLinejoin="round" />
      <path d="M104 224L152 186L200 224" stroke="#F59E0B" strokeWidth="6" strokeLinecap="round" strokeLinejoin="round" />
      <path d="M104 224L152 186L200 224" stroke="#2B1D0E" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
      <rect x="142" y="246" width="20" height="34" rx="3" fill="#1E2A4A" />
      {/* Windows */}
      <g fill="#1E2A4A">
        <rect x="266" y="102" width="14" height="14" rx="2" /><rect x="290" y="102" width="14" height="14" rx="2" /><rect x="314" y="102" width="12" height="14" rx="2" fill="#FFFDF8" stroke="#2B1D0E" strokeWidth="1.4" />
        <rect x="266" y="130" width="14" height="14" rx="2" fill="#FFFDF8" stroke="#2B1D0E" strokeWidth="1.4" /><rect x="290" y="130" width="14" height="14" rx="2" /><rect x="314" y="130" width="12" height="14" rx="2" />
        <rect x="266" y="158" width="14" height="14" rx="2" /><rect x="290" y="158" width="14" height="14" rx="2" fill="#FFFDF8" stroke="#2B1D0E" strokeWidth="1.4" /><rect x="314" y="158" width="12" height="14" rx="2" />
        <rect x="166" y="132" width="14" height="12" rx="2" fill="#F59E0B" /><rect x="192" y="132" width="14" height="12" rx="2" />
        <rect x="374" y="148" width="14" height="12" rx="2" fill="#F59E0B" /><rect x="398" y="148" width="14" height="12" rx="2" />
        <rect x="374" y="176" width="14" height="12" rx="2" /><rect x="398" y="176" width="14" height="12" rx="2" fill="#F59E0B" />
      </g>
      {/* Trees */}
      <g>
        <path d="M52 280V250" stroke="#2B1D0E" strokeWidth="2.4" strokeLinecap="round" />
        <circle cx="52" cy="240" r="16" fill="#BBF7D0" stroke="#2B1D0E" strokeWidth="1.7" />
        <path d="M566 280V248" stroke="#2B1D0E" strokeWidth="2.4" strokeLinecap="round" />
        <circle cx="566" cy="238" r="18" fill="#BBF7D0" stroke="#2B1D0E" strokeWidth="1.7" />
      </g>
      {/* AI sparkle */}
      <path d="M292 44L296 56L308 60L296 64L292 76L288 64L276 60L288 56Z" fill="#FFFFFF" stroke="#2B1D0E" strokeWidth="1.5" strokeLinejoin="round" />
      {/* Wave ground */}
      <path d="M0 280Q160 264 320 280T640 280V320H0V280Z" fill="#FFFDF8" stroke="#2B1D0E" strokeWidth="1.8" />
    </svg>
  );
}

export function MascotBot({ className = "h-10 w-10" }: { className?: string }) {
  return (
    <svg viewBox="0 0 64 64" className={className} fill="none" aria-hidden>
      {/* Roof hat */}
      <path d="M14 26L32 10L50 26H14Z" fill="#F59E0B" stroke="#2B1D0E" strokeWidth="2.2" strokeLinejoin="round" />
      <circle cx="32" cy="7" r="3" fill="#FFFDF8" stroke="#2B1D0E" strokeWidth="1.8" />
      {/* Round head */}
      <rect x="14" y="25" width="36" height="29" rx="14" fill="#FFFDF8" stroke="#2B1D0E" strokeWidth="2.2" />
      <rect x="20" y="32" width="24" height="14" rx="7" fill="#1E2A4A" />
      <circle cx="27" cy="39" r="2.6" fill="#FACC89" />
      <circle cx="37" cy="39" r="2.6" fill="#FACC89" />
    </svg>
  );
}

export function SellerAvatar({ kind, className = "h-10 w-10" }: { kind: "stubborn" | "friendly" | "hurry"; className?: string }) {
  const accent = kind === "stubborn" ? "#F59E0B" : kind === "friendly" ? "#16A34A" : "#2563EB";
  const bg = kind === "stubborn" ? "#FEF3C7" : kind === "friendly" ? "#DCFCE7" : "#DBEAFE";
  return (
    <svg viewBox="0 0 80 80" className={className} fill="none" aria-hidden>
      <circle cx="40" cy="40" r="36" fill={bg} stroke={accent} strokeWidth="2.5" />
      {/* Shoulders */}
      <path d="M16 70C18 54 27 48 40 48C53 48 62 54 64 70" fill="#1E2A4A" stroke="#2B1D0E" strokeWidth="1.8" />
      {kind === "stubborn" && (
        <>
          <path d="M23 58C31 53 49 53 57 58" stroke="#FACC89" strokeWidth="5" strokeLinecap="round" />
          <path d="M26 63C34 59 46 59 54 63" stroke="#FFFDF8" strokeWidth="4.5" strokeLinecap="round" />
        </>
      )}
      {kind === "hurry" && (
        <>
          <path d="M51 64L56 52L45 50" stroke="#FACC89" strokeWidth="5" strokeLinecap="round" strokeLinejoin="round" />
          <circle cx="46" cy="50" r="5" fill="#FFFDF8" stroke="#2B1D0E" strokeWidth="1.8" />
          <path d="M46 47V50L48 51" stroke="#2B1D0E" strokeWidth="1.4" strokeLinecap="round" />
        </>
      )}
      <circle cx="40" cy="32" r="14" fill="#FDE1C3" stroke="#2B1D0E" strokeWidth="1.8" />
      <path d="M26 30C27 20 33 16 40 16C48 16 53 21 54 30C49 25 44 24 40 24C35 24 30 26 26 30Z" fill="#2B1D0E" />
      {kind === "stubborn" && <path d="M32 29L37 31M48 29L43 31" stroke="#2B1D0E" strokeWidth="1.8" strokeLinecap="round" />}
      <circle cx="35" cy="34" r="1.7" fill="#2B1D0E" />
      <circle cx="45" cy="34" r="1.7" fill="#2B1D0E" />
      {kind === "stubborn" && <path d="M35 41H45" stroke="#2B1D0E" strokeWidth="1.8" strokeLinecap="round" />}
      {kind === "friendly" && <path d="M34 39C36 43 44 43 46 39" stroke="#2B1D0E" strokeWidth="1.8" strokeLinecap="round" />}
      {kind === "hurry" && <path d="M36 40C38 39 42 39 44 41" stroke="#2B1D0E" strokeWidth="1.8" strokeLinecap="round" />}
    </svg>
  );
}

export function HandshakeKeyDoodle({ className = "h-24 w-36" }: { className?: string }) {
  return (
    <svg viewBox="0 0 160 110" className={className} fill="none" aria-hidden>
      <circle cx="80" cy="56" r="44" fill="#FEF3C7" stroke="#F0DCC0" strokeWidth="1.5" />
      <path d="M36 52L80 18L124 52" stroke="#2B1D0E" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" />
      <circle cx="96" cy="48" r="12" fill="#FACC89" stroke="#2B1D0E" strokeWidth="2" />
      <circle cx="96" cy="48" r="4" fill="#FFFDF8" stroke="#2B1D0E" strokeWidth="1.5" />
      <path d="M106 56L128 78M118 68L124 62M123 73L129 67" stroke="#2B1D0E" strokeWidth="2.2" strokeLinecap="round" />
      <path d="M34 72L58 58C64 55 72 56 77 62L92 74" stroke="#1E2A4A" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" />
      <path d="M46 82L68 70" stroke="#F59E0B" strokeWidth="2.4" strokeLinecap="round" />
    </svg>
  );
}

export function EmptyHouseDoodle({ className = "h-24 w-36" }: { className?: string }) {
  return (
    <svg viewBox="0 0 160 110" className={className} fill="none" aria-hidden>
      <path d="M34 52L72 24L110 52V88H34V52Z" fill="#FFFDF8" stroke="#2B1D0E" strokeWidth="2" strokeLinejoin="round" />
      <path d="M28 54L72 20L116 54" stroke="#F59E0B" strokeWidth="5" strokeLinecap="round" strokeLinejoin="round" />
      <path d="M28 54L72 20L116 54" stroke="#2B1D0E" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
      <rect x="64" y="64" width="16" height="24" rx="2" fill="#FCE9CF" stroke="#2B1D0E" strokeWidth="1.6" />
      {/* Magnifier */}
      <circle cx="106" cy="68" r="15" fill="#FEF3C7" fillOpacity="0.85" stroke="#2B1D0E" strokeWidth="2" />
      <path d="M117 79L132 94" stroke="#1E2A4A" strokeWidth="4" strokeLinecap="round" />
    </svg>
  );
}

export function ErrorDoodle({ className = "h-24 w-36" }: { className?: string }) {
  return (
    <svg viewBox="0 0 140 100" className={className} fill="none" aria-hidden>
      <path d="M70 16L114 84H26L70 16Z" fill="#FEE2E2" stroke="#2B1D0E" strokeWidth="2" strokeLinejoin="round" />
      <path d="M70 40V60" stroke="#DC2626" strokeWidth="3.5" strokeLinecap="round" />
      <circle cx="70" cy="70" r="2.8" fill="#DC2626" />
    </svg>
  );
}

export function ScribbleUnderline({ className = "w-full h-3" }: { className?: string }) {
  return (
    <svg viewBox="0 0 260 14" className={className} fill="none" preserveAspectRatio="none" aria-hidden>
      <path d="M3 10C58 2 142 13 257 5" stroke="#F59E0B" strokeWidth="4.5" strokeLinecap="round" />
    </svg>
  );
}

export function TinyHousesDivider() {
  return (
    <div className="flex items-center justify-center gap-3 py-1 opacity-70" aria-hidden>
      <span className="h-px flex-1 bg-[#E6CEAB]" />
      <svg viewBox="0 0 120 24" className="h-5 w-28" fill="none">
        <path d="M6 21V11L14 5L22 11V21H6Z" fill="#FCE9CF" stroke="#2B1D0E" strokeWidth="1.4" strokeLinejoin="round" />
        <rect x="34" y="6" width="14" height="15" rx="1.5" fill="#FACC89" stroke="#2B1D0E" strokeWidth="1.4" />
        <path d="M58 21V12L66 6L74 12V21H58Z" fill="#FFFDF8" stroke="#2B1D0E" strokeWidth="1.4" strokeLinejoin="round" />
        <rect x="84" y="4" width="13" height="17" rx="1.5" fill="#1E2A4A" stroke="#2B1D0E" strokeWidth="1.3" />
        <path d="M104 21V13L110 8L116 13V21H104Z" fill="#FCE9CF" stroke="#2B1D0E" strokeWidth="1.4" strokeLinejoin="round" />
      </svg>
      <span className="h-px flex-1 bg-[#E6CEAB]" />
    </div>
  );
}

export function FooterSkyline() {
  return (
    <svg viewBox="0 0 1200 44" className="h-8 w-full opacity-25" preserveAspectRatio="xMidYMax slice" fill="none" aria-hidden>
      <path d="M0 44V34H42V18H74V34H106V24L124 12L142 24V34H184V10H226V34H280V22H312V34H372V16L392 4L412 16V34H470V24H514V34H580V14H624V34H690V22H736V34H790V8H832V34H888V24L908 12L928 24V34H994V18H1038V34H1090V12H1136V34H1200V44H0Z" fill="#FACC89" />
    </svg>
  );
}

export function SparkleIcon({ className = "h-4 w-4" }: { className?: string }) {
  return (
    <svg viewBox="0 0 24 24" className={className} fill="none" aria-hidden>
      <path d="M12 2L14.6 9.4L22 12L14.6 14.6L12 22L9.4 14.6L2 12L9.4 9.4Z" fill="#F59E0B" stroke="#2B1D0E" strokeWidth="1.4" strokeLinejoin="round" />
    </svg>
  );
}

/** Large illustrated building scene for the right half of the Home hero. */
export function HeroBuildingScene({ className = "w-full h-full" }: { className?: string }) {
  return (
    <svg viewBox="0 0 560 460" className={className} fill="none" role="img" aria-label="Illustrated city apartment towers, house, trees, sun, clouds and AI scan ring">
      {/* Sun with soft halo */}
      <circle cx="448" cy="96" r="54" fill="#FEF3C7" opacity="0.7" />
      <circle cx="448" cy="96" r="34" fill="#F59E0B" stroke="#2B1D0E" strokeWidth="2" />
      {/* Drifting clouds */}
      <path d="M56 112C56 97 70 86 85 90C96 76 118 79 125 94C140 94 148 107 141 118H64C59 118 56 115 56 112Z" fill="#FFFDF8" stroke="#2B1D0E" strokeWidth="1.8" strokeLinejoin="round" />
      <path d="M312 72C312 62 323 55 333 59C340 50 355 52 360 62C370 63 375 72 370 79H318C314 79 312 76 312 72Z" fill="#FFFDF8" stroke="#2B1D0E" strokeWidth="1.6" strokeLinejoin="round" />
      {/* Rotating AI scan ring around main tower */}
      <ellipse cx="272" cy="226" rx="164" ry="152" stroke="#1E2A4A" strokeWidth="2" strokeDasharray="10 10" opacity="0.38" className="bz-spin-slow bz-ambient" />
      <circle cx="272" cy="226" r="134" stroke="#F59E0B" strokeWidth="1.6" strokeDasharray="5 7" opacity="0.65" />
      {/* Smaller left tower */}
      <rect x="86" y="196" width="84" height="196" rx="6" fill="#FCE9CF" stroke="#2B1D0E" strokeWidth="2" />
      <g fill="#FFFDF8" stroke="#2B1D0E" strokeWidth="1.5">
        <rect x="104" y="218" width="18" height="16" rx="2" /><rect x="134" y="218" width="18" height="16" rx="2" />
        <rect x="104" y="248" width="18" height="16" rx="2" fill="#F59E0B" /><rect x="134" y="248" width="18" height="16" rx="2" />
        <rect x="104" y="278" width="18" height="16" rx="2" /><rect x="134" y="278" width="18" height="16" rx="2" fill="#1E2A4A" />
      </g>
      {/* Smaller right tower */}
      <rect x="372" y="176" width="90" height="216" rx="6" fill="#FFFDF8" stroke="#2B1D0E" strokeWidth="2" />
      <g fill="#FACC89" stroke="#2B1D0E" strokeWidth="1.5">
        <rect x="392" y="200" width="18" height="16" rx="2" /><rect x="424" y="200" width="18" height="16" rx="2" fill="#1E2A4A" />
        <rect x="392" y="232" width="18" height="16" rx="2" fill="#FFFDF8" /><rect x="424" y="232" width="18" height="16" rx="2" />
        <rect x="392" y="264" width="18" height="16" rx="2" /><rect x="424" y="264" width="18" height="16" rx="2" fill="#FFFDF8" />
        <rect x="392" y="296" width="18" height="16" rx="2" fill="#1E2A4A" /><rect x="424" y="296" width="18" height="16" rx="2" />
      </g>
      {/* Tall main apartment tower */}
      <rect x="206" y="114" width="132" height="278" rx="8" fill="#FACC89" stroke="#2B1D0E" strokeWidth="2.4" />
      <rect x="234" y="96" width="76" height="18" rx="4" fill="#1E2A4A" stroke="#2B1D0E" strokeWidth="2" />
      {/* Main tower window grid */}
      <g stroke="#2B1D0E" strokeWidth="1.6">
        <rect x="226" y="138" width="22" height="20" rx="3" fill="#FFFDF8" />
        <rect x="261" y="138" width="22" height="20" rx="3" fill="#1E2A4A" />
        <rect x="296" y="138" width="22" height="20" rx="3" fill="#FFFDF8" />
        <rect x="226" y="172" width="22" height="20" rx="3" fill="#1E2A4A" />
        <rect x="261" y="172" width="22" height="20" rx="3" fill="#FFFDF8" />
        <rect x="296" y="172" width="22" height="20" rx="3" fill="#F59E0B" />
        <rect x="226" y="206" width="22" height="20" rx="3" fill="#FFFDF8" />
        <rect x="261" y="206" width="22" height="20" rx="3" fill="#F59E0B" />
        <rect x="296" y="206" width="22" height="20" rx="3" fill="#1E2A4A" />
        <rect x="226" y="240" width="22" height="20" rx="3" fill="#F59E0B" />
        <rect x="261" y="240" width="22" height="20" rx="3" fill="#FFFDF8" />
        <rect x="296" y="240" width="22" height="20" rx="3" fill="#FFFDF8" />
        <rect x="226" y="274" width="22" height="20" rx="3" fill="#1E2A4A" />
        <rect x="261" y="274" width="22" height="20" rx="3" fill="#1E2A4A" />
        <rect x="296" y="274" width="22" height="20" rx="3" fill="#F59E0B" />
      </g>
      {/* Main tower entrance */}
      <rect x="252" y="336" width="40" height="56" rx="5" fill="#1E2A4A" stroke="#2B1D0E" strokeWidth="2" />
      {/* Bobbing location pin on top of main tower */}
      <g className="bz-bob bz-ambient">
        <path d="M272 42C258 42 248 52 248 65C248 82 272 100 272 100C272 100 296 82 296 65C296 52 286 42 272 42Z" fill="#1E2A4A" stroke="#2B1D0E" strokeWidth="2.2" />
        <circle cx="272" cy="65" r="9" fill="#FACC89" stroke="#2B1D0E" strokeWidth="1.6" />
      </g>
      {/* Cozy house with roof in foreground left */}
      <path d="M126 322L178 282L230 322V392H126V322Z" fill="#FFFDF8" stroke="#2B1D0E" strokeWidth="2.2" strokeLinejoin="round" />
      <path d="M116 324L178 274L240 324" stroke="#F59E0B" strokeWidth="9" strokeLinecap="round" strokeLinejoin="round" />
      <path d="M116 324L178 274L240 324" stroke="#2B1D0E" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" />
      <rect x="164" y="346" width="28" height="46" rx="4" fill="#FACC89" stroke="#2B1D0E" strokeWidth="1.8" />
      {/* Trees */}
      <path d="M68 392V348" stroke="#2B1D0E" strokeWidth="3" strokeLinecap="round" />
      <circle cx="68" cy="332" r="24" fill="#BBF7D0" stroke="#2B1D0E" strokeWidth="2" />
      <path d="M486 392V344" stroke="#2B1D0E" strokeWidth="3" strokeLinecap="round" />
      <circle cx="486" cy="326" r="26" fill="#BBF7D0" stroke="#2B1D0E" strokeWidth="2" />
      {/* Ground line */}
      <path d="M24 392H536" stroke="#2B1D0E" strokeWidth="2.6" strokeLinecap="round" />
      <path d="M84 410H476" stroke="#D99B38" strokeWidth="2" strokeLinecap="round" strokeDasharray="8 8" opacity="0.65" />
    </svg>
  );
}

/** Mini range bar SVG illustration for the featured card (no numbers). */
export function RangeBarMiniDoodle({ className = "w-full h-14" }: { className?: string }) {
  return (
    <svg viewBox="0 0 280 56" className={className} fill="none" aria-hidden>
      <rect x="10" y="26" width="260" height="12" rx="6" fill="#F5E7D2" stroke="#2B1D0E" strokeWidth="1.4" />
      <rect x="68" y="26" width="132" height="12" rx="6" fill="#FACC89" stroke="#2B1D0E" strokeWidth="1.4" />
      <rect x="130" y="20" width="8" height="24" rx="3" fill="#1E2A4A" />
      <rect x="210" y="20" width="7" height="24" rx="3" fill="#DC2626" />
      <circle cx="213.5" cy="11" r="4.5" fill="#DC2626" />
      <circle cx="134" cy="11" r="4.5" fill="#1E2A4A" />
    </svg>
  );
}

/** Small house with rising arrow doodle for Market snapshot card (no numbers). */
export function MarketTrendDoodle({ className = "w-full h-16" }: { className?: string }) {
  return (
    <svg viewBox="0 0 200 64" className={className} fill="none" aria-hidden>
      <path d="M16 54H184" stroke="#E6CEAB" strokeWidth="2" strokeLinecap="round" />
      <path d="M26 42L46 28L66 42V54H26V42Z" fill="#FCE9CF" stroke="#2B1D0E" strokeWidth="1.7" strokeLinejoin="round" />
      <rect x="41" y="44" width="10" height="10" rx="1.5" fill="#1E2A4A" />
      <path d="M84 46L116 34L142 38L174 16" stroke="#F59E0B" strokeWidth="3.2" strokeLinecap="round" strokeLinejoin="round" />
      <path d="M162 16H174V28" stroke="#1E2A4A" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" />
      <circle cx="84" cy="46" r="3.5" fill="#1E2A4A" />
      <circle cx="116" cy="34" r="3.5" fill="#1E2A4A" />
      <circle cx="142" cy="38" r="3.5" fill="#1E2A4A" />
    </svg>
  );
}

/** Simple hand-drawn house outline for the CTA banner. */
export function CtaHouseDoodle({ className = "h-16 w-20" }: { className?: string }) {
  return (
    <svg viewBox="0 0 80 64" className={className} fill="none" aria-hidden>
      <path d="M12 32L40 10L68 32V56H12V32Z" fill="#FFFDF8" stroke="#2B1D0E" strokeWidth="2.2" strokeLinejoin="round" />
      <path d="M6 34L40 6L74 34" stroke="#1E2A4A" strokeWidth="4" strokeLinecap="round" strokeLinejoin="round" />
      <rect x="32" y="38" width="16" height="18" rx="3" fill="#FACC89" stroke="#2B1D0E" strokeWidth="1.8" />
    </svg>
  );
}
