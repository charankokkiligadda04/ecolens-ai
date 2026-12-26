/**
 * Color-aware, soft-shaded SVG item illustrations for EcoLens AI.
 * Dynamically adapts item silhouette AND tint color from the AI-detected item name
 * (e.g., "Crushed blue plastic bottle" -> crushed glossy blue bottle,
 * "Black plastic trash bag" -> glossy black tied garbage bag,
 * "Brown paper bag" -> kraft brown paper bag).
 */

const COLOR_MAP = {
  black: { fill: "#334155", mid: "#1E293B", dark: "#0F172A", hi: "#64748B", cap: "#0F172A" },
  white: { fill: "#F8FAFC", mid: "#E2E8F0", dark: "#94A3B8", hi: "#FFFFFF", cap: "#CBD5E1" },
  clear: { fill: "#E0F2FE", mid: "#BAE6FD", dark: "#38BDF8", hi: "#FFFFFF", cap: "#0284C7" },
  transparent: { fill: "#E0F2FE", mid: "#BAE6FD", dark: "#38BDF8", hi: "#FFFFFF", cap: "#0284C7" },
  blue: { fill: "#60A5FA", mid: "#2563EB", dark: "#1D4ED8", hi: "#DBEAFE", cap: "#1E40AF" },
  green: { fill: "#4ADE80", mid: "#16A34A", dark: "#15803D", hi: "#DCFCE7", cap: "#166534" },
  yellow: { fill: "#FDE047", mid: "#FACC15", dark: "#CA8A04", hi: "#FEF9C3", cap: "#A16207" },
  red: { fill: "#F87171", mid: "#DC2626", dark: "#991B1B", hi: "#FEE2E2", cap: "#7F1D1D" },
  pink: { fill: "#F472B6", mid: "#DB2777", dark: "#9D174D", hi: "#FCE7F3", cap: "#BE185D" },
  purple: { fill: "#C084FC", mid: "#9333EA", dark: "#6B21A8", hi: "#F3E8FF", cap: "#7E22CE" },
  orange: { fill: "#FB923C", mid: "#EA580C", dark: "#9A3412", hi: "#FFEDD5", cap: "#C2410C" },
  brown: { fill: "#D6A36A", mid: "#A97142", dark: "#6F4518", hi: "#F3E1C8", cap: "#5C3A14" },
  amber: { fill: "#F59E0B", mid: "#B45309", dark: "#78350F", hi: "#FEF3C7", cap: "#451A03" },
  silver: { fill: "#E2E8F0", mid: "#94A3B8", dark: "#475569", hi: "#FFFFFF", cap: "#334155" },
  grey: { fill: "#CBD5E1", mid: "#64748B", dark: "#334155", hi: "#F1F5F9", cap: "#1E293B" },
  gray: { fill: "#CBD5E1", mid: "#64748B", dark: "#334155", hi: "#F1F5F9", cap: "#1E293B" },
};

export function detectColorPalette(itemName = "", fallback = "clear") {
  const s = String(itemName || "").toLowerCase();
  for (const key of Object.keys(COLOR_MAP)) {
    if (new RegExp(`\\b${key}\\b`).test(s)) return COLOR_MAP[key];
  }
  return COLOR_MAP[fallback] || COLOR_MAP.clear;
}

export function resolveSpecificItemKey(itemName = "", material = "", category = "", isEwaste = false) {
  const s = `${itemName} ${material}`.toLowerCase();
  const cat = String(category || "").toLowerCase();

  // E-Waste / Electronics
  if (/battery|batteries|aa cell|aaa cell|lithium|power bank/.test(s)) return "battery";
  if (/cfl|led bulb|bulb|tube light|fluorescent/.test(s)) return "bulb";
  if (/charger|cable|usb|wire|cord|adapter/.test(s)) return "cable";
  if (/phone|smartphone|mobile|tablet|screen|laptop|earbud|remote|pcb|circuit|motherboard|router|keyboard/.test(s) || cat === "electronic" || isEwaste) {
    return "electronics";
  }

  // Hazardous / Medical
  if (/syringe|needle|injection/.test(s)) return "syringe";
  if (/medicine|tablet|capsule|pill|syrup|pharma|band-aid|bandage|medical/.test(s)) return "medicine";
  if (/paint|thinner|solvent|pesticide|acid|bleach|chemical|aerosol|spray|cleaner|lighter/.test(s) || cat === "hazardous") {
    return "chemical";
  }

  // Organic / Food items FIRST if clearly edible/plant/biodegradable (prevents "bread rolls" matching cardboard "roll"!)
  if (
    (cat === "biodegradable" && !/\b(paper|cardboard|box|bag|cup)\b/.test(s)) ||
    /\b(bread|rolls?|loaf|loaves|banana|apple|orange|lemon|citrus|mango|vegetable|vegetables|tomato|onion|garlic|cabbage|lettuce|eggplant|zucchini|cucumber|celery|pepper|pumpkin|seeds?|cores?|egg|eggshell|eggshells|food scrap|leftover|peel|peels|tea|coffee|leaf|leaves|flower)\b/.test(s)
  ) {
    if (/\b(egg|eggshell|eggshells)\b/.test(s)) return "eggshell";
    if (/\bbanana\b/.test(s)) return "banana";
    if (/\b(apple|orange|lemon|citrus|mango|fruit)\b/.test(s)) return "fruit";
    if (/\b(tea|coffee)\b/.test(s)) return "tea_coffee";
    if (/\b(leaf|leaves|celery|scallion|green onion|flower|plant|garden|grass|marigold)\b/.test(s)) return "leaf";
    return "food_scraps";
  }

  // Paper bags & paper items BEFORE generic "bag" or "box"! (strict word boundaries)
  if (/\b(paper bag|kraft bag|brown bag|paper pouch)\b/.test(s)) return "paper_bag";
  if (/\b(tissue|wipe|napkin|paper towel|toilet paper)\b/.test(s)) return "tissue";
  if (/\b(plate|paper plate|disposable plate)\b/.test(s)) return "paper_plate";
  if (/\b(cardboard|corrugated|carton|paper roll|cardboard roll|toilet roll|paper tube|paper box)\b/.test(s)) return "cardboard";
  if (/\b(paper|newspaper|magazine|book|envelope|sheet)\b/.test(s) && !/\bplastic\b/.test(s)) return "paper";

  // Trash / Garbage bags BEFORE carry bags
  if (/trash bag|garbage bag|bin bag|black bag|refuse bag|rubbish bag/.test(s)) return "trash_bag";

  // Plastic & Packaging (specific items BEFORE generic bottle!)
  if (/wrapper|chips|snack|sachet|candy|chocolate|biscuit|lays|kurkure|packet/.test(s) && !/milk/.test(s)) {
    return "wrapper";
  }
  if (/milk pouch|milk bag|milk packet/.test(s)) return "milk_pouch";
  if (/carry bag|plastic bag|shopping bag|polythene|cover|covers|\bbag\b|\bbags\b/.test(s)) return "plastic_bag";
  if (/cutlery|spoon|fork|knife|straw|straws/.test(s)) return "cutlery";
  if (/plastic box|container|tub|tray|food box|takeaway|styrofoam|thermocol|foam/.test(s)) return "plastic_box";
  if (/cup|cups|bowl|bowls/.test(s)) return "plastic_cup";
  if (/cap\b|caps\b|lid\b|lids\b/.test(s)) return "bottle_cap";
  if (/bottle|pet\b|hdpe|soda bottle|water bottle|jug/.test(s) && !/glass/.test(s)) return "plastic_bottle";

  // Metal
  if (/foil/.test(s)) return "foil";
  if (/tin can|food can|tin\b|steel can/.test(s)) return "tin_can";
  if (/soda can|beverage can|aluminum can|aluminium can|\bcan\b|\bcans\b|metal/.test(s)) return "soda_can";

  // Glass & Ceramic
  if (/mirror|ceramic|porcelain|mug|crockery/.test(s)) return "ceramic";
  if (/glass|jar|amber/.test(s)) return "glass_bottle";

  // Organic / Biodegradable
  if (/banana|peel/.test(s)) return "banana";
  if (/apple|orange|lemon|mango|fruit/.test(s)) return "fruit";
  if (/tea|coffee/.test(s)) return "tea_coffee";
  if (/leaf|leaves|flower|plant|garden|grass|marigold/.test(s)) return "leaf";
  if (/egg|bread|rice|veg|vegetable|food|organic|scrap|leftover/.test(s) || cat === "biodegradable") {
    return "food_scraps";
  }

  // Misc Residual
  if (/diaper|sanitary|cigarette|slipper|rubber|rope|balloon/.test(s) || cat === "residual") {
    return "other_residual";
  }

  return "plastic_bottle";
}

export function ItemIllustration({ itemKey = "plastic_bottle", itemName = "", className = "h-20 w-24" }) {
  const isCrushed = /crush|crumpl|squish|flat/.test(String(itemName || "").toLowerCase());
  const uid = `${itemKey}-${String(itemName || "").replace(/[^a-z0-9]/gi, "").slice(0, 10)}`;

  switch (itemKey) {
    case "trash_bag": {
      const c = detectColorPalette(itemName, "black");
      return (
        <svg viewBox="0 0 96 80" className={className} fill="none">
          <defs>
            <radialGradient id={`tb-${uid}`} cx="38%" cy="32%" r="70%">
              <stop offset="0%" stopColor={c.hi} stopOpacity="0.85" />
              <stop offset="45%" stopColor={c.fill} />
              <stop offset="100%" stopColor={c.dark} />
            </radialGradient>
          </defs>
          <ellipse cx="48" cy="72" rx="26" ry="4.5" fill="#0F172A" opacity="0.14" />
          {/* Tied ears */}
          <path d="M40 16l-7-9c5 1 11 4 14 9h-7ZM56 16l7-9c-5 1-11 4-14 9h7Z" fill={c.mid} stroke={c.dark} strokeWidth="1.5" />
          {/* Knot band */}
          <rect x="39" y="15" width="18" height="5" rx="2.5" fill={c.dark} />
          {/* Plump glossy sack body */}
          <path
            d="M39 20C27 25 18 42 20 57c1 10 12 15 28 15s27-5 28-15c2-15-7-32-19-37H39Z"
            fill={`url(#tb-${uid})`}
            stroke={c.dark}
            strokeWidth="1.6"
          />
          <path d="M31 32c-3 8-3 18-1 25" stroke={c.hi} strokeWidth="3" strokeLinecap="round" opacity="0.45" />
          <path d="M56 38c3 6 4 12 3 19" stroke={c.dark} strokeWidth="2.2" strokeLinecap="round" opacity="0.3" />
        </svg>
      );
    }

    case "plastic_bag": {
      const c = detectColorPalette(itemName, "clear");
      return (
        <svg viewBox="0 0 96 80" className={className} fill="none">
          <defs>
            <linearGradient id={`pb-${uid}`} x1="15%" y1="10%" x2="85%" y2="95%">
              <stop offset="0%" stopColor={c.hi} />
              <stop offset="50%" stopColor={c.fill} />
              <stop offset="100%" stopColor={c.dark} stopOpacity="0.88" />
            </linearGradient>
          </defs>
          <ellipse cx="48" cy="72" rx="24" ry="4" fill="#0F172A" opacity="0.12" />
          {/* Handles */}
          <path d="M32 24c0-13 5-16 8-16s5 3 5 16M51 24c0-13 2-16 5-16s8 3 8 16" stroke={c.dark} strokeWidth="4.5" strokeLinecap="round" opacity="0.7" />
          {/* Crinkled carry bag body */}
          <path
            d="M25 22h16c1 7 13 7 14 0h16l4 42c0 5-5 8-12 8H33c-7 0-12-3-12-8l4-42Z"
            fill={`url(#pb-${uid})`}
            stroke={c.dark}
            strokeWidth="1.6"
          />
          <path d="M30 34c4 10 2 22 4 31M58 32c-3 11 0 22-2 32" stroke="#FFFFFF" strokeWidth="2.5" strokeLinecap="round" opacity="0.55" />
          <path d="M38 46c6 3 14 3 20-1" stroke={c.dark} strokeWidth="1.6" strokeLinecap="round" opacity="0.25" />
        </svg>
      );
    }

    case "paper_bag": {
      const c = detectColorPalette(itemName, "brown");
      return (
        <svg viewBox="0 0 96 80" className={className} fill="none">
          <defs>
            <linearGradient id={`pab-${uid}`} x1="0" y1="0" x2="1" y2="1">
              <stop offset="0%" stopColor={c.hi} />
              <stop offset="55%" stopColor={c.fill} />
              <stop offset="100%" stopColor={c.dark} />
            </linearGradient>
          </defs>
          <ellipse cx="48" cy="72" rx="23" ry="4" fill="#451A03" opacity="0.14" />
          {/* Twisted paper handles */}
          <path d="M37 22c0-11 5-14 11-14s11 3 11 14" stroke="#78350F" strokeWidth="3" strokeLinecap="round" fill="none" />
          {/* Side gusset fold */}
          <path d="M64 21l8 5-2 42-8 3V21Z" fill={c.dark} opacity="0.65" />
          {/* Main kraft front */}
          <path d="M26 22l38-1-2 50H24l2-49Z" fill={`url(#pab-${uid})`} stroke="#78350F" strokeWidth="1.6" />
          {/* Jagged folded top rim */}
          <path d="M26 22l6-4 6 4 6-4 6 4 6-4 8 3" stroke="#78350F" strokeWidth="1.5" fill="none" />
          {/* Recycled symbol subtle stamp */}
          <circle cx="44" cy="48" r="9" fill="#78350F" opacity="0.14" />
          <path d="M40 48l4-6 4 6h-8Z" fill="#78350F" opacity="0.32" />
        </svg>
      );
    }

    case "plastic_bottle": {
      const c = detectColorPalette(itemName, "clear");
      return (
        <svg viewBox="0 0 96 80" className={className} fill="none">
          <defs>
            <linearGradient id={`btl-${uid}`} x1="0%" y1="0%" x2="100%" y2="0%">
              <stop offset="0%" stopColor={c.dark} stopOpacity="0.55" />
              <stop offset="28%" stopColor={c.hi} stopOpacity="0.92" />
              <stop offset="65%" stopColor={c.fill} stopOpacity="0.9" />
              <stop offset="100%" stopColor={c.dark} stopOpacity="0.72" />
            </linearGradient>
          </defs>
          <ellipse cx="48" cy="73" rx="16" ry="3.5" fill="#0F172A" opacity="0.14" />
          {/* Cap */}
          <rect x="41" y="6" width="14" height="7" rx="2" fill={c.cap} />
          <path d="M41 11h14" stroke="#FFFFFF" strokeWidth="1" opacity="0.45" />
          {/* Neck ring */}
          <rect x="40" y="13" width="16" height="3" rx="1.5" fill={c.dark} opacity="0.5" />
          {/* Realistic bottle silhouette (normal or crushed!) */}
          {isCrushed ? (
            <path
              d="M41 16h14l7 10-4 8 5 7-6 10 3 13c0 5-5 8-12 8s-12-3-12-8l3-13-6-10 5-7-4-8 7-10Z"
              fill={`url(#btl-${uid})`}
              stroke={c.dark}
              strokeWidth="1.6"
            />
          ) : (
            <path
              d="M41 16h14l9 12v36c0 5-5 8-16 8s-16-3-16-8V28l9-12Z"
              fill={`url(#btl-${uid})`}
              stroke={c.dark}
              strokeWidth="1.6"
            />
          )}
          {/* Bottle ribs */}
          <path d="M35 33h26M35 55h26M36 62h24" stroke={c.dark} strokeWidth="1.2" opacity="0.28" />
          {/* Label band */}
          <rect x="33" y="37" width="30" height="14" rx="2.5" fill={c.mid} opacity="0.9" />
          <rect x="37" y="42" width="22" height="4" rx="2" fill="#FFFFFF" opacity="0.7" />
          {/* Specular glass reflection */}
          <path d="M40 24v40" stroke="#FFFFFF" strokeWidth="3.5" strokeLinecap="round" opacity="0.55" />
        </svg>
      );
    }

    case "plastic_box":
    case "plastic_cup": {
      const c = detectColorPalette(itemName, "white");
      return (
        <svg viewBox="0 0 96 80" className={className} fill="none">
          <defs>
            <linearGradient id={`box-${uid}`} x1="0" y1="0" x2="1" y2="1">
              <stop offset="0%" stopColor={c.hi} />
              <stop offset="55%" stopColor={c.fill} />
              <stop offset="100%" stopColor={c.dark} />
            </linearGradient>
          </defs>
          <ellipse cx="48" cy="70" rx="28" ry="4" fill="#0F172A" opacity="0.13" />
          {itemKey === "plastic_box" ? (
            <>
              {/* Clean clamshell food container / styrofoam tray */}
              <path d="M16 36h64l-6 26c-1 4-4 6-8 6H30c-4 0-7-2-8-6l-6-26Z" fill={`url(#box-${uid})`} stroke={c.dark} strokeWidth="1.8" />
              <path d="M14 34c1-11 6-16 14-16h40c8 0 13 5 14 16H14Z" fill={c.hi} stroke={c.dark} strokeWidth="1.8" />
              <path d="M15 35h66" stroke={c.dark} strokeWidth="2.2" />
              <path d="M35 45v16M61 45v16" stroke={c.dark} strokeWidth="1.3" opacity="0.45" />
              <rect x="42" y="38" width="12" height="3" rx="1.5" fill={c.dark} opacity="0.35" />
            </>
          ) : (
            <>
              <path d="M26 20h44l-6 44c0 4-4 6-8 6H40c-4 0-8-2-8-6l-6-44Z" fill={`url(#box-${uid})`} stroke={c.dark} strokeWidth="1.8" />
              <ellipse cx="48" cy="20" rx="22" ry="5" fill={c.hi} stroke={c.dark} strokeWidth="1.8" />
              <path d="M35 30l3 30" stroke="#FFFFFF" strokeWidth="3" strokeLinecap="round" opacity="0.7" />
            </>
          )}
        </svg>
      );
    }

    case "wrapper":
      return (
        <svg viewBox="0 0 96 80" className={className} fill="none">
          <defs>
            <linearGradient id={`wr-${uid}`} x1="0" y1="0" x2="1" y2="1">
              <stop offset="0%" stopColor="#60A5FA" />
              <stop offset="50%" stopColor="#2563EB" />
              <stop offset="100%" stopColor="#1E3A8A" />
            </linearGradient>
          </defs>
          <ellipse cx="48" cy="72" rx="22" ry="3.5" fill="#0F172A" opacity="0.14" />
          <path d="M24 12l6 3 6-3 6 3 6-3 6 3 6-3 6 3 6-3v52l-6 3-6-3-6 3-6-3-6 3-6-3-6 3-6-3V12Z" fill={`url(#wr-${uid})`} stroke="#1E3A8A" strokeWidth="1.6" />
          <rect x="26" y="25" width="44" height="28" rx="6" fill="#FACC15" />
          <ellipse cx="48" cy="39" rx="17" ry="10" fill="#EF4444" />
          <text x="48" y="42.5" textAnchor="middle" fill="#FFF" fontSize="9.5" fontWeight="900" fontFamily="sans-serif">CHIPS</text>
          <path d="M28 19h40M28 59h40" stroke="#BFDBFE" strokeWidth="2" opacity="0.65" />
        </svg>
      );

    case "milk_pouch":
      return (
        <svg viewBox="0 0 96 80" className={className} fill="none">
          <ellipse cx="48" cy="72" rx="22" ry="3.5" fill="#0F172A" opacity="0.12" />
          <rect x="24" y="14" width="48" height="54" rx="7" fill="#E0F2FE" stroke="#0284C7" strokeWidth="2" />
          <rect x="24" y="14" width="48" height="12" rx="5" fill="#0284C7" />
          <rect x="24" y="54" width="48" height="14" rx="5" fill="#0EA5E9" />
          <text x="48" y="44" textAnchor="middle" fill="#0369A1" fontSize="11" fontWeight="900" fontFamily="sans-serif">MILK</text>
        </svg>
      );

    case "cutlery":
      return (
        <svg viewBox="0 0 96 80" className={className} fill="none">
          <ellipse cx="48" cy="72" rx="26" ry="3.5" fill="#0F172A" opacity="0.12" />
          <rect x="18" y="10" width="6" height="56" rx="3" transform="rotate(-12 18 10)" fill="#EF4444" />
          <rect x="30" y="9" width="6" height="58" rx="3" transform="rotate(6 30 9)" fill="#38BDF8" />
          <ellipse cx="58" cy="24" rx="10" ry="13" fill="#F1F5F9" stroke="#64748B" strokeWidth="2" />
          <rect x="55" y="36" width="6" height="32" rx="3" fill="#F1F5F9" stroke="#64748B" strokeWidth="2" />
          <rect x="70" y="50" width="16" height="14" rx="4" fill="#2563EB" />
        </svg>
      );

    case "bottle_cap": {
      const c = detectColorPalette(itemName, "blue");
      return (
        <svg viewBox="0 0 96 80" className={className} fill="none">
          <ellipse cx="48" cy="68" rx="24" ry="4" fill="#0F172A" opacity="0.14" />
          <circle cx="40" cy="44" r="19" fill={c.mid} stroke={c.dark} strokeWidth="2.5" />
          <circle cx="40" cy="44" r="12" fill={c.hi} opacity="0.45" />
          <circle cx="62" cy="30" r="14" fill="#EF4444" stroke="#991B1B" strokeWidth="2.5" />
        </svg>
      );
    }

    case "soda_can": {
      const c = detectColorPalette(itemName, "red");
      return (
        <svg viewBox="0 0 96 80" className={className} fill="none">
          <defs>
            <linearGradient id={`can-${uid}`} x1="0" y1="0" x2="1" y2="0">
              <stop offset="0%" stopColor={c.dark} />
              <stop offset="35%" stopColor={c.hi} />
              <stop offset="70%" stopColor={c.mid} />
              <stop offset="100%" stopColor={c.dark} />
            </linearGradient>
          </defs>
          <ellipse cx="48" cy="72" rx="18" ry="3.5" fill="#0F172A" opacity="0.16" />
          <rect x="30" y="14" width="36" height="52" rx="6" fill={`url(#can-${uid})`} stroke={c.dark} strokeWidth="1.8" />
          <ellipse cx="48" cy="14" rx="18" ry="5" fill="#E2E8F0" stroke="#64748B" strokeWidth="1.8" />
          <ellipse cx="48" cy="66" rx="18" ry="5" fill="#94A3B8" stroke="#475569" strokeWidth="1.5" />
          <path d="M30 36c12-6 24 6 36 0v12c-12 6-24-6-36 0V36Z" fill="#FFFFFF" opacity="0.88" />
        </svg>
      );
    }

    case "tin_can":
      return (
        <svg viewBox="0 0 96 80" className={className} fill="none">
          <defs>
            <linearGradient id={`tin-${uid}`} x1="0" y1="0" x2="1" y2="0">
              <stop offset="0%" stopColor="#64748B" />
              <stop offset="35%" stopColor="#F8FAFC" />
              <stop offset="75%" stopColor="#CBD5E1" />
              <stop offset="100%" stopColor="#475569" />
            </linearGradient>
          </defs>
          <ellipse cx="48" cy="72" rx="24" ry="4" fill="#0F172A" opacity="0.16" />
          <rect x="26" y="18" width="44" height="48" rx="4" fill={`url(#tin-${uid})`} stroke="#475569" strokeWidth="2" />
          <ellipse cx="48" cy="18" rx="22" ry="6" fill="#E2E8F0" stroke="#475569" strokeWidth="2" />
          <path d="M26 30h44M26 40h44M26 50h44M26 59h44" stroke="#64748B" strokeWidth="1.5" opacity="0.6" />
        </svg>
      );

    case "foil":
      return (
        <svg viewBox="0 0 96 80" className={className} fill="none">
          <ellipse cx="48" cy="71" rx="24" ry="4" fill="#0F172A" opacity="0.15" />
          <path d="M24 38l8-20 18-7 20 11 5 20-12 20-23 5-16-12V38Z" fill="#CBD5E1" stroke="#475569" strokeWidth="2" />
          <path d="M32 18l14 18 20-14M46 36L26 52M46 36l18 22M46 36l24 5" stroke="#64748B" strokeWidth="1.8" />
          <path d="M35 23l12 8-5 12" fill="#FFFFFF" opacity="0.9" />
        </svg>
      );

    case "glass_bottle": {
      const c = detectColorPalette(itemName, "amber");
      return (
        <svg viewBox="0 0 96 80" className={className} fill="none">
          <defs>
            <linearGradient id={`gl-${uid}`} x1="0" y1="0" x2="1" y2="0">
              <stop offset="0%" stopColor={c.dark} />
              <stop offset="30%" stopColor={c.hi} />
              <stop offset="70%" stopColor={c.mid} />
              <stop offset="100%" stopColor={c.dark} />
            </linearGradient>
          </defs>
          <ellipse cx="48" cy="73" rx="16" ry="3.5" fill="#0F172A" opacity="0.16" />
          <rect x="42" y="6" width="12" height="18" rx="2.5" fill={`url(#gl-${uid})`} stroke={c.dark} strokeWidth="1.8" />
          <path d="M42 24L30 38v27a6 6 0 0 0 6 6h24a6 6 0 0 0 6-6V38L54 24H42Z" fill={`url(#gl-${uid})`} stroke={c.dark} strokeWidth="1.8" />
          <path d="M38 38v24" stroke="#FFFFFF" strokeWidth="3.5" strokeLinecap="round" opacity="0.55" />
        </svg>
      );
    }

    case "ceramic":
      return (
        <svg viewBox="0 0 96 80" className={className} fill="none">
          <ellipse cx="44" cy="68" rx="22" ry="4" fill="#0F172A" opacity="0.14" />
          <rect x="24" y="22" width="38" height="40" rx="6" fill="#F1F5F9" stroke="#475569" strokeWidth="2" />
          <path d="M62 30h9a9 9 0 0 1 0 18h-9" stroke="#475569" strokeWidth="4.5" fill="none" />
          <path d="M40 22l5 16-7 10 9 14" stroke="#EF4444" strokeWidth="2.8" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
      );

    case "cardboard":
      return (
        <svg viewBox="0 0 96 80" className={className} fill="none">
          <ellipse cx="48" cy="72" rx="28" ry="4" fill="#451A03" opacity="0.14" />
          <path d="M18 30l30-14 30 14v30L48 72 18 60V30Z" fill="#D97706" stroke="#78350F" strokeWidth="2" />
          <path d="M18 30l30 14 30-14" stroke="#78350F" strokeWidth="2" fill="#F59E0B" />
          <path d="M48 44v28" stroke="#78350F" strokeWidth="2" />
          <path d="M33 23l30 14" stroke="#FEF3C7" strokeWidth="4" opacity="0.7" />
        </svg>
      );

    case "paper":
    case "tissue":
      return (
        <svg viewBox="0 0 96 80" className={className} fill="none">
          <ellipse cx="48" cy="71" rx="22" ry="3.5" fill="#0F172A" opacity="0.12" />
          <rect x="22" y="12" width="44" height="54" rx="4" transform="rotate(-6 22 12)" fill="#FEF3C7" stroke="#A8A29E" strokeWidth="1.8" />
          <rect x="28" y="14" width="44" height="52" rx="4" fill="#FFFFFF" stroke="#94A3B8" strokeWidth="2" />
          <path d="M36 27h28M36 37h28M36 47h18M36 56h24" stroke="#94A3B8" strokeWidth="2.5" strokeLinecap="round" />
        </svg>
      );

    case "paper_plate":
      return (
        <svg viewBox="0 0 96 80" className={className} fill="none">
          <ellipse cx="48" cy="44" rx="34" ry="24" fill="#F8FAFC" stroke="#94A3B8" strokeWidth="2.5" />
          <ellipse cx="48" cy="44" rx="23" ry="15" fill="#FFFFFF" stroke="#CBD5E1" strokeWidth="2" />
        </svg>
      );

    case "eggshell":
      return (
        <svg viewBox="0 0 96 80" className={className} fill="none">
          <ellipse cx="48" cy="70" rx="28" ry="4" fill="#78350F" opacity="0.14" />
          {/* Back cracked brown eggshell */}
          <path d="M40 48c0-14 9-24 20-24s20 10 20 24c0 9-8 16-20 16s-20-7-20-16Z" fill="#D6A36A" stroke="#78350F" strokeWidth="2" />
          <path d="M42 44l7-6 6 5 7-6 6 5 8-5" stroke="#FFFBEB" strokeWidth="2.5" strokeLinejoin="round" />
          {/* Front white cracked eggshell half */}
          <path d="M18 46l7-7 7 6 7-7 7 6 7-5v13c0 10-8 16-18 16s-17-6-17-16V46Z" fill="#FEF3C7" stroke="#92400E" strokeWidth="2" />
          <path d="M26 52c3 5 8 8 14 8" stroke="#FFFFFF" strokeWidth="2.5" strokeLinecap="round" opacity="0.8" />
        </svg>
      );

    case "banana":
      return (
        <svg viewBox="0 0 96 80" className={className} fill="none">
          <ellipse cx="48" cy="71" rx="24" ry="4" fill="#78350F" opacity="0.14" />
          <path d="M42 12h12l-2 11H44l-2-11Z" fill="#78350F" />
          <path d="M44 23c-14 7-22 22-19 38 9-5 17-14 19-28V23Z" fill="#FACC15" stroke="#A16207" strokeWidth="2" />
          <path d="M52 23c14 7 22 22 19 38-9-5-17-14-19-28V23Z" fill="#FDE047" stroke="#A16207" strokeWidth="2" />
          <path d="M44 23h8v34c-3 4-5 4-8 0V23Z" fill="#FEF9C3" stroke="#CA8A04" strokeWidth="1.8" />
        </svg>
      );

    case "fruit":
      return (
        <svg viewBox="0 0 96 80" className={className} fill="none">
          <ellipse cx="48" cy="70" rx="26" ry="4" fill="#0F172A" opacity="0.14" />
          <circle cx="38" cy="44" r="21" fill="#EF4444" stroke="#991B1B" strokeWidth="2" />
          <circle cx="62" cy="47" r="16" fill="#F97316" stroke="#9A3412" strokeWidth="2" />
          <path d="M38 23c2-8 9-10 12-9-1 7-7 10-12 9Z" fill="#16A34A" />
        </svg>
      );

    case "tea_coffee":
      return (
        <svg viewBox="0 0 96 80" className={className} fill="none">
          <ellipse cx="48" cy="54" rx="26" ry="13" fill="#78350F" />
          <path d="M26 52c5-16 17-21 22-21s17 5 22 21H26Z" fill="#92400E" />
          <path d="M38 26c-2-7 5-11 5-16M55 26c-2-7 5-11 5-16" stroke="#16A34A" strokeWidth="3" strokeLinecap="round" />
        </svg>
      );

    case "leaf":
      return (
        <svg viewBox="0 0 96 80" className={className} fill="none">
          <path d="M20 62C20 30 42 14 74 14c0 32-18 52-54 48Z" fill="#22C55E" stroke="#15803D" strokeWidth="2.4" />
          <path d="M24 58c16-16 32-28 48-42" stroke="#DCFCE7" strokeWidth="3.5" strokeLinecap="round" />
        </svg>
      );

    case "food_scraps":
      return (
        <svg viewBox="0 0 96 80" className={className} fill="none">
          <defs>
            <linearGradient id={`fs-${uid}`} x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#FCD34D" />
              <stop offset="55%" stopColor="#F59E0B" />
              <stop offset="100%" stopColor="#B45309" />
            </linearGradient>
          </defs>
          <ellipse cx="48" cy="69" rx="34" ry="5" fill="#0F172A" opacity="0.14" />
          {/* Realistic organic food scraps / leftover rice & veg mound */}
          <path
            d="M14 66c3-22 16-40 34-40s31 18 34 40c-12 4-56 4-68 0Z"
            fill={`url(#fs-${uid})`}
            stroke="#92400E"
            strokeWidth="1.8"
          />
          {/* Rice & grain texture bits */}
          <ellipse cx="34" cy="49" rx="4" ry="2" transform="rotate(-18 34 49)" fill="#FEF3C7" />
          <ellipse cx="48" cy="39" rx="4.5" ry="2" transform="rotate(14 48 39)" fill="#FEF3C7" />
          <ellipse cx="60" cy="47" rx="4" ry="2" transform="rotate(-10 60 47)" fill="#FEF3C7" />
          <ellipse cx="44" cy="58" rx="4.5" ry="2" transform="rotate(8 44 58)" fill="#FEF9C3" />
          {/* Veggie scrap accents */}
          <circle cx="38" cy="40" r="3.5" fill="#EF4444" />
          <circle cx="56" cy="56" r="3.8" fill="#16A34A" />
          <path d="M62 60c6-6 12-5 14 2-6 4-11 3-14-2Z" fill="#22C55E" stroke="#15803D" strokeWidth="1.2" />
          <path d="M22 61c4-7 10-7 13-1-4 4-9 4-13 1Z" fill="#EA580C" />
        </svg>
      );

    case "battery":
      return (
        <svg viewBox="0 0 96 80" className={className} fill="none">
          <ellipse cx="48" cy="72" rx="18" ry="3.5" fill="#0F172A" opacity="0.16" />
          <rect x="40" y="7" width="16" height="7" rx="2" fill="#94A3B8" stroke="#475569" strokeWidth="1.8" />
          <rect x="30" y="14" width="36" height="54" rx="7" fill="#2563EB" stroke="#1E3A8A" strokeWidth="2" />
          <rect x="30" y="14" width="36" height="16" rx="5" fill="#FACC15" />
          <path d="M51 35l-8 13h7l-4 13 11-15h-7l1-11Z" fill="#FDE047" />
        </svg>
      );

    case "bulb":
      return (
        <svg viewBox="0 0 96 80" className={className} fill="none">
          <circle cx="48" cy="30" r="20" fill="#FEF08A" stroke="#CA8A04" strokeWidth="2.5" />
          <rect x="38" y="49" width="20" height="13" rx="3" fill="#CBD5E1" stroke="#475569" strokeWidth="2" />
          <rect x="41" y="62" width="14" height="6" rx="2" fill="#64748B" />
        </svg>
      );

    case "cable":
      return (
        <svg viewBox="0 0 96 80" className={className} fill="none">
          <rect x="20" y="16" width="18" height="20" rx="4" fill="#334155" />
          <rect x="25" y="8" width="3.5" height="8" fill="#94A3B8" />
          <rect x="31" y="8" width="3.5" height="8" fill="#94A3B8" />
          <path d="M29 36c0 24 36 4 36 24 0 9-18 9-18 0" stroke="#F59E0B" strokeWidth="6" strokeLinecap="round" fill="none" />
          <rect x="60" y="58" width="14" height="11" rx="2.5" fill="#475569" />
        </svg>
      );

    case "electronics":
      return (
        <svg viewBox="0 0 96 80" className={className} fill="none">
          <rect x="30" y="10" width="36" height="58" rx="7" fill="#1E293B" stroke="#0F172A" strokeWidth="2.5" />
          <rect x="34" y="16" width="28" height="42" rx="3" fill="#38BDF8" opacity="0.85" />
          <path d="M39 24l12 14-7 7 13 11" stroke="#FFFFFF" strokeWidth="2.8" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
      );

    case "syringe":
      return (
        <svg viewBox="0 0 96 80" className={className} fill="none">
          <path d="M66 18l12-10" stroke="#64748B" strokeWidth="3" strokeLinecap="round" />
          <rect x="30" y="32" width="40" height="16" rx="4" transform="rotate(-40 30 32)" fill="#E0F2FE" stroke="#0284C7" strokeWidth="2.2" />
          <path d="M20 58l14-12" stroke="#EF4444" strokeWidth="4.5" strokeLinecap="round" />
        </svg>
      );

    case "medicine":
      return (
        <svg viewBox="0 0 96 80" className={className} fill="none">
          <rect x="18" y="18" width="30" height="46" rx="6" fill="#F8FAFC" stroke="#94A3B8" strokeWidth="2" />
          <circle cx="33" cy="32" r="6" fill="#EF4444" />
          <circle cx="33" cy="50" r="6" fill="#38BDF8" />
          <rect x="56" y="26" width="22" height="38" rx="5" fill="#FCA5A5" stroke="#DC2626" strokeWidth="2" />
          <rect x="60" y="16" width="14" height="10" rx="2" fill="#DC2626" />
        </svg>
      );

    case "chemical":
      return (
        <svg viewBox="0 0 96 80" className={className} fill="none">
          <rect x="28" y="18" width="40" height="50" rx="7" fill="#DC2626" stroke="#7F1D1D" strokeWidth="2" />
          <rect x="36" y="9" width="24" height="9" rx="2.5" fill="#475569" />
          <polygon points="48,30 60,54 36,54" fill="#FACC15" stroke="#7F1D1D" strokeWidth="1.8" />
          <rect x="46.5" y="38" width="3" height="8" rx="1.5" fill="#7F1D1D" />
          <circle cx="48" cy="50" r="1.8" fill="#7F1D1D" />
        </svg>
      );

    default:
      return (
        <svg viewBox="0 0 96 80" className={className} fill="none">
          <rect x="24" y="24" width="48" height="42" rx="8" fill="#94A3B8" stroke="#475569" strokeWidth="2" />
          <path d="M34 24l5-10h18l5 10" fill="#CBD5E1" stroke="#475569" strokeWidth="2" />
          <path d="M40 36v18M48 36v18M56 36v18" stroke="#F8FAFC" strokeWidth="3.5" strokeLinecap="round" />
        </svg>
      );
  }
}
