/**
 * Bespoke, crisp multi-color SVG illustrations for specific waste items.
 * Matches detected item names & materials dynamically (across English & fallback material types)
 * so mixed waste segregation boards show distinct, recognizable item visuals instead of repeating one icon.
 */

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

  // Plastic & Packaging (specific items BEFORE generic bottle!)
  if (/wrapper|chips|snack|sachet|candy|chocolate|biscuit|lays|kurkure|packet/.test(s) && !/milk/.test(s)) {
    return "wrapper";
  }
  if (/milk pouch|milk bag|milk packet/.test(s)) return "milk_pouch";
  if (/carry bag|plastic bag|shopping bag|polythene|cover|covers/.test(s)) return "plastic_bag";
  if (/cutlery|spoon|fork|knife|straw|straws/.test(s)) return "cutlery";
  if (/cup|cups|container|tub|tray|box.*plastic|styrofoam|thermocol|foam/.test(s)) return "plastic_cup";
  if (/cap\b|caps\b|lid\b|lids\b/.test(s)) return "bottle_cap";
  if (/bottle|pet\b|hdpe|soda bottle|water bottle|jug/.test(s) && !/glass/.test(s)) return "plastic_bottle";

  // Metal
  if (/foil/.test(s)) return "foil";
  if (/tin can|food can|tin\b|steel can/.test(s)) return "tin_can";
  if (/soda can|beverage can|aluminum can|aluminium can|\bcan\b|\bcans\b|metal/.test(s)) return "soda_can";

  // Glass & Ceramic
  if (/mirror|ceramic|porcelain|mug|crockery/.test(s)) return "ceramic";
  if (/glass|jar|amber/.test(s)) return "glass_bottle";

  // Paper & Cardboard
  if (/tissue|wipe|napkin|paper towel|toilet paper/.test(s)) return "tissue";
  if (/plate|paper plate|disposable plate/.test(s)) return "paper_plate";
  if (/cardboard|carton|corrugated|box|roll|tube/.test(s)) return "cardboard";
  if (/paper|newspaper|magazine|book|envelope|sheet/.test(s)) return "paper";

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

export function ItemIllustration({ itemKey = "plastic_bottle", className = "h-16 w-16" }) {
  switch (itemKey) {
    case "plastic_bag":
      return (
        <svg viewBox="0 0 80 72" className={className} fill="none">
          <rect x="8" y="22" width="28" height="38" rx="7" fill="#38BDF8" opacity="0.92" />
          <path d="M14 22c0-10 4-14 8-14s8 4 8 14" stroke="#0284C7" strokeWidth="4" strokeLinecap="round" fill="none" />
          <rect x="26" y="18" width="28" height="42" rx="8" fill="#F472B6" />
          <path d="M32 18c0-9 4-13 8-13s8 4 8 13" stroke="#DB2777" strokeWidth="4" strokeLinecap="round" fill="none" />
          <path d="M31 32c5 4 11 1 18 5" stroke="#FCE7F3" strokeWidth="2.5" strokeLinecap="round" />
          <rect x="46" y="26" width="24" height="34" rx="6" fill="#FACC15" opacity="0.95" />
          <path d="M51 26c0-7 3-10 7-10s7 3 7 10" stroke="#CA8A04" strokeWidth="3.5" strokeLinecap="round" fill="none" />
        </svg>
      );

    case "plastic_bottle":
      return (
        <svg viewBox="0 0 80 72" className={className} fill="none">
          {/* Clear blue bottle */}
          <rect x="18" y="8" width="10" height="6" rx="2" fill="#EF4444" />
          <path d="M17 14h12l4 9v34a6 6 0 0 1-6 6h-8a6 6 0 0 1-6-6V23l4-9Z" fill="#BAE6FD" stroke="#0284C7" strokeWidth="2" />
          <rect x="13" y="31" width="20" height="12" rx="2" fill="#0EA5E9" />
          <path d="M17 24v26" stroke="#fff" strokeWidth="2" strokeLinecap="round" opacity="0.7" />
          {/* Green soda bottle */}
          <rect x="48" y="10" width="10" height="6" rx="2" fill="#15803D" />
          <path d="M47 16h12l4 8v33a6 6 0 0 1-6 6h-8a6 6 0 0 1-6-6V24l4-8Z" fill="#4ADE80" stroke="#15803D" strokeWidth="2" />
          <rect x="43" y="32" width="20" height="12" rx="2" fill="#16A34A" />
          <path d="M47 25v24" stroke="#DCFCE7" strokeWidth="2" strokeLinecap="round" opacity="0.75" />
        </svg>
      );

    case "wrapper":
      return (
        <svg viewBox="0 0 80 72" className={className} fill="none">
          {/* Crinkled snack packet */}
          <path d="M18 14l6 3 5-3 6 3 5-3 6 3 6-3 6 3v40l-6 3-6-3-5 3-6-3-5 3-6-3-6 3V14Z" fill="#2563EB" stroke="#1E3A8A" strokeWidth="1.8" />
          <rect x="20" y="23" width="38" height="24" rx="5" fill="#FACC15" />
          <ellipse cx="39" cy="35" rx="14" ry="8" fill="#EF4444" />
          <text x="39" y="38.5" textAnchor="middle" fill="#FFF" fontSize="8" fontWeight="800" fontFamily="sans-serif">CHIPS</text>
          <path d="M22 18h34" stroke="#93C5FD" strokeWidth="2" opacity="0.7" />
          <path d="M22 52h34" stroke="#93C5FD" strokeWidth="2" opacity="0.7" />
        </svg>
      );

    case "milk_pouch":
      return (
        <svg viewBox="0 0 80 72" className={className} fill="none">
          <rect x="20" y="14" width="40" height="46" rx="6" fill="#E0F2FE" stroke="#0284C7" strokeWidth="2" />
          <rect x="20" y="14" width="40" height="10" rx="4" fill="#0284C7" />
          <rect x="20" y="48" width="40" height="12" rx="4" fill="#0EA5E9" />
          <text x="40" y="40" textAnchor="middle" fill="#0369A1" fontSize="9.5" fontWeight="800" fontFamily="sans-serif">MILK</text>
          <path d="M26 29h28" stroke="#38BDF8" strokeWidth="2" opacity="0.5" />
        </svg>
      );

    case "cutlery":
      return (
        <svg viewBox="0 0 80 72" className={className} fill="none">
          {/* Straws */}
          <rect x="14" y="12" width="5" height="48" rx="2.5" transform="rotate(-10 14 12)" fill="#EF4444" />
          <rect x="24" y="10" width="5" height="50" rx="2.5" transform="rotate(6 24 10)" fill="#38BDF8" />
          {/* Plastic spoon */}
          <ellipse cx="48" cy="22" rx="9" ry="12" fill="#E2E8F0" stroke="#94A3B8" strokeWidth="2" />
          <rect x="45" y="33" width="6" height="29" rx="3" fill="#E2E8F0" stroke="#94A3B8" strokeWidth="2" />
          {/* Cap */}
          <rect x="57" y="47" width="16" height="12" rx="4" fill="#2563EB" />
          <rect x="57" y="45" width="16" height="4" rx="2" fill="#60A5FA" />
        </svg>
      );

    case "plastic_cup":
      return (
        <svg viewBox="0 0 80 72" className={className} fill="none">
          {/* Clear cup */}
          <path d="M12 18h26l-4 40H16L12 18Z" fill="#E0F2FE" stroke="#64748B" strokeWidth="2" />
          <ellipse cx="25" cy="18" rx="13" ry="3.5" fill="#F8FAFC" stroke="#64748B" strokeWidth="2" />
          <path d="M18 28l2 22" stroke="#fff" strokeWidth="2.5" strokeLinecap="round" opacity="0.8" />
          {/* Takeaway tub container */}
          <rect x="42" y="34" width="30" height="22" rx="5" fill="#F1F5F9" stroke="#64748B" strokeWidth="2" />
          <rect x="39" y="30" width="36" height="6" rx="3" fill="#CBD5E1" stroke="#64748B" strokeWidth="1.8" />
        </svg>
      );

    case "bottle_cap":
      return (
        <svg viewBox="0 0 80 72" className={className} fill="none">
          <circle cx="32" cy="40" r="16" fill="#2563EB" stroke="#1D4ED8" strokeWidth="2.5" />
          <circle cx="32" cy="40" r="10" fill="#60A5FA" opacity="0.5" />
          <circle cx="52" cy="28" r="13" fill="#EF4444" stroke="#B91C1C" strokeWidth="2.5" />
          <circle cx="52" cy="28" r="8" fill="#FCA5A5" opacity="0.45" />
        </svg>
      );

    case "soda_can":
      return (
        <svg viewBox="0 0 80 72" className={className} fill="none">
          <rect x="24" y="14" width="32" height="46" rx="6" fill="#EF4444" stroke="#991B1B" strokeWidth="2" />
          <ellipse cx="40" cy="14" rx="16" ry="4.5" fill="#CBD5E1" stroke="#64748B" strokeWidth="2" />
          <ellipse cx="40" cy="60" rx="16" ry="4.5" fill="#94A3B8" stroke="#64748B" strokeWidth="1.8" />
          <path d="M24 34c10-6 22 6 32 0v10c-10 6-22-6-32 0V34Z" fill="#FFF" opacity="0.9" />
          <rect x="37" y="12" width="6" height="3" rx="1.5" fill="#475569" />
        </svg>
      );

    case "tin_can":
      return (
        <svg viewBox="0 0 80 72" className={className} fill="none">
          <rect x="20" y="18" width="40" height="42" rx="4" fill="#CBD5E1" stroke="#475569" strokeWidth="2" />
          <ellipse cx="40" cy="18" rx="20" ry="5.5" fill="#E2E8F0" stroke="#475569" strokeWidth="2" />
          <path d="M20 28h40M20 36h40M20 44h40M20 52h40" stroke="#94A3B8" strokeWidth="2" />
          <ellipse cx="22" cy="54" rx="12" ry="6" fill="#F1F5F9" stroke="#475569" strokeWidth="1.8" />
        </svg>
      );

    case "foil":
      return (
        <svg viewBox="0 0 80 72" className={className} fill="none">
          <path d="M22 36l6-18 16-6 18 10 4 18-10 18-20 4-14-10V36Z" fill="#CBD5E1" stroke="#64748B" strokeWidth="2" />
          <path d="M28 18l12 16 18-12M40 34l-18 12M40 34l16 20M40 34l20 4" stroke="#64748B" strokeWidth="1.8" />
          <path d="M31 23l10 7-4 10" fill="#F8FAFC" opacity="0.85" />
        </svg>
      );

    case "glass_bottle":
      return (
        <svg viewBox="0 0 80 72" className={className} fill="none">
          <rect x="34" y="6" width="12" height="16" rx="3" fill="#B45309" stroke="#78350F" strokeWidth="2" />
          <path d="M34 22l-10 12v25a5 5 0 0 0 5 5h22a5 5 0 0 0 5-5V34L46 22H34Z" fill="#D97706" stroke="#78350F" strokeWidth="2" />
          <rect x="29" y="39" width="22" height="12" rx="2" fill="#FEF3C7" opacity="0.85" />
          <path d="M30 32v22" stroke="#FDE68A" strokeWidth="2.5" strokeLinecap="round" opacity="0.7" />
        </svg>
      );

    case "ceramic":
      return (
        <svg viewBox="0 0 80 72" className={className} fill="none">
          <rect x="20" y="22" width="32" height="34" rx="6" fill="#E2E8F0" stroke="#475569" strokeWidth="2" />
          <path d="M52 28h8a8 8 0 0 1 0 16h-8" stroke="#475569" strokeWidth="4" fill="none" />
          <path d="M32 22l4 14-6 8 8 12" stroke="#EF4444" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
      );

    case "cardboard":
      return (
        <svg viewBox="0 0 80 72" className={className} fill="none">
          <path d="M14 28l26-12 26 12v28L40 66 14 56V28Z" fill="#D97706" stroke="#92400E" strokeWidth="2" />
          <path d="M14 28l26 12 26-12" stroke="#92400E" strokeWidth="2" fill="#F59E0B" />
          <path d="M40 40v26" stroke="#92400E" strokeWidth="2" />
          <path d="M27 22l26 12" stroke="#FEF3C7" strokeWidth="3" opacity="0.7" />
        </svg>
      );

    case "paper":
    case "tissue":
      return (
        <svg viewBox="0 0 80 72" className={className} fill="none">
          <rect x="18" y="12" width="38" height="48" rx="4" transform="rotate(-6 18 12)" fill="#FEF3C7" stroke="#A8A29E" strokeWidth="2" />
          <rect x="24" y="14" width="36" height="46" rx="4" fill="#FFFFFF" stroke="#94A3B8" strokeWidth="2" />
          <path d="M30 25h24M30 33h24M30 41h16M30 49h20" stroke="#94A3B8" strokeWidth="2.5" strokeLinecap="round" />
        </svg>
      );

    case "paper_plate":
      return (
        <svg viewBox="0 0 80 72" className={className} fill="none">
          <ellipse cx="40" cy="36" rx="28" ry="22" fill="#F8FAFC" stroke="#94A3B8" strokeWidth="2.5" />
          <ellipse cx="40" cy="36" rx="19" ry="14" fill="#FFFFFF" stroke="#CBD5E1" strokeWidth="2" />
        </svg>
      );

    case "banana":
      return (
        <svg viewBox="0 0 80 72" className={className} fill="none">
          <path d="M34 14h12l-2 10H36l-2-10Z" fill="#78350F" />
          <path d="M36 24c-12 6-18 18-16 32 8-4 14-12 16-24v-8Z" fill="#FACC15" stroke="#CA8A04" strokeWidth="2" />
          <path d="M44 24c12 6 18 18 16 32-8-4-14-12-16-24v-8Z" fill="#FDE047" stroke="#CA8A04" strokeWidth="2" />
          <path d="M36 24h8v28c-3 4-5 4-8 0V24Z" fill="#FEF9C3" stroke="#CA8A04" strokeWidth="1.8" />
        </svg>
      );

    case "fruit":
      return (
        <svg viewBox="0 0 80 72" className={className} fill="none">
          <circle cx="32" cy="40" r="18" fill="#EF4444" stroke="#991B1B" strokeWidth="2" />
          <circle cx="52" cy="42" r="14" fill="#F97316" stroke="#C2410C" strokeWidth="2" />
          <path d="M32 22c2-7 8-8 10-8-1 6-6 9-10 8Z" fill="#16A34A" />
        </svg>
      );

    case "tea_coffee":
      return (
        <svg viewBox="0 0 80 72" className={className} fill="none">
          <ellipse cx="40" cy="48" rx="22" ry="12" fill="#78350F" />
          <path d="M22 46c4-14 14-18 18-18s14 4 18 18H22Z" fill="#92400E" />
          <path d="M32 24c-2-6 4-10 4-14M46 24c-2-6 4-10 4-14" stroke="#16A34A" strokeWidth="2.5" strokeLinecap="round" />
        </svg>
      );

    case "leaf":
      return (
        <svg viewBox="0 0 80 72" className={className} fill="none">
          <path d="M18 54C18 28 36 14 62 14c0 26-14 44-44 40Z" fill="#22C55E" stroke="#15803D" strokeWidth="2.2" />
          <path d="M20 52c14-14 26-24 40-36" stroke="#DCFCE7" strokeWidth="3" strokeLinecap="round" />
        </svg>
      );

    case "food_scraps":
      return (
        <svg viewBox="0 0 80 72" className={className} fill="none">
          <circle cx="28" cy="42" r="14" fill="#EF4444" stroke="#B91C1C" strokeWidth="2" />
          <circle cx="52" cy="44" r="12" fill="#22C55E" stroke="#15803D" strokeWidth="2" />
          <path d="M28 24c6-12 22-10 24 4-8 8-20 8-24-4Z" fill="#FACC15" stroke="#CA8A04" strokeWidth="2" />
          <path d="M18 52c12 8 34 8 44 0" stroke="#15803D" strokeWidth="3" strokeLinecap="round" />
        </svg>
      );

    case "battery":
      return (
        <svg viewBox="0 0 80 72" className={className} fill="none">
          <rect x="33" y="8" width="14" height="6" rx="2" fill="#94A3B8" stroke="#475569" strokeWidth="1.8" />
          <rect x="24" y="14" width="32" height="48" rx="6" fill="#2563EB" stroke="#1E3A8A" strokeWidth="2" />
          <rect x="24" y="14" width="32" height="14" rx="4" fill="#FACC15" />
          <path d="M43 32l-7 11h6l-3 11 9-13h-6l1-9Z" fill="#FDE047" />
        </svg>
      );

    case "bulb":
      return (
        <svg viewBox="0 0 80 72" className={className} fill="none">
          <circle cx="40" cy="28" r="18" fill="#FEF08A" stroke="#CA8A04" strokeWidth="2.5" />
          <rect x="31" y="45" width="18" height="12" rx="3" fill="#CBD5E1" stroke="#475569" strokeWidth="2" />
          <rect x="34" y="57" width="12" height="5" rx="2" fill="#64748B" />
          <path d="M35 28c2-6 8-6 10 0" stroke="#CA8A04" strokeWidth="2.5" strokeLinecap="round" />
        </svg>
      );

    case "cable":
      return (
        <svg viewBox="0 0 80 72" className={className} fill="none">
          <rect x="18" y="14" width="16" height="18" rx="4" fill="#334155" />
          <rect x="22" y="8" width="3" height="6" fill="#94A3B8" />
          <rect x="27" y="8" width="3" height="6" fill="#94A3B8" />
          <path d="M26 32c0 22 30 2 30 20 0 8-16 8-16 0" stroke="#F59E0B" strokeWidth="5" strokeLinecap="round" fill="none" />
          <rect x="50" y="52" width="12" height="10" rx="2" fill="#475569" />
        </svg>
      );

    case "electronics":
      return (
        <svg viewBox="0 0 80 72" className={className} fill="none">
          <rect x="24" y="10" width="32" height="52" rx="6" fill="#334155" stroke="#0F172A" strokeWidth="2.5" />
          <rect x="28" y="16" width="24" height="36" rx="2" fill="#38BDF8" opacity="0.85" />
          <path d="M32 22l10 12-6 6 12 10" stroke="#F8FAFC" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" />
          <circle cx="40" cy="57" r="2.2" fill="#94A3B8" />
        </svg>
      );

    case "syringe":
      return (
        <svg viewBox="0 0 80 72" className={className} fill="none">
          <path d="M56 16l10-8" stroke="#64748B" strokeWidth="2.5" strokeLinecap="round" />
          <rect x="26" y="28" width="34" height="14" rx="3" transform="rotate(-40 26 28)" fill="#E0F2FE" stroke="#0284C7" strokeWidth="2" />
          <path d="M18 52l12-10" stroke="#EF4444" strokeWidth="4" strokeLinecap="round" />
        </svg>
      );

    case "medicine":
      return (
        <svg viewBox="0 0 80 72" className={className} fill="none">
          <rect x="16" y="18" width="26" height="40" rx="6" fill="#F8FAFC" stroke="#94A3B8" strokeWidth="2" />
          <circle cx="29" cy="30" r="5" fill="#EF4444" />
          <circle cx="29" cy="46" r="5" fill="#38BDF8" />
          <rect x="48" y="24" width="18" height="34" rx="5" fill="#FCA5A5" stroke="#DC2626" strokeWidth="2" />
          <rect x="51" y="16" width="12" height="8" rx="2" fill="#DC2626" />
        </svg>
      );

    case "chemical":
      return (
        <svg viewBox="0 0 80 72" className={className} fill="none">
          <rect x="24" y="18" width="32" height="44" rx="6" fill="#DC2626" stroke="#7F1D1D" strokeWidth="2" />
          <rect x="30" y="10" width="20" height="8" rx="2" fill="#475569" />
          <polygon points="40,28 50,48 30,48" fill="#FACC15" stroke="#7F1D1D" strokeWidth="1.5" />
          <rect x="39" y="34" width="2" height="7" rx="1" fill="#7F1D1D" />
          <circle cx="40" cy="44" r="1.4" fill="#7F1D1D" />
        </svg>
      );

    default:
      return (
        <svg viewBox="0 0 80 72" className={className} fill="none">
          <rect x="20" y="22" width="40" height="36" rx="8" fill="#94A3B8" stroke="#475569" strokeWidth="2" />
          <path d="M28 22l4-8h16l4 8" fill="#CBD5E1" stroke="#475569" strokeWidth="2" />
          <path d="M34 34v14M40 34v14M46 34v14" stroke="#F8FAFC" strokeWidth="3" strokeLinecap="round" />
        </svg>
      );
  }
}
