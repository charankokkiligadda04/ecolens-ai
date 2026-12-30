import { useEffect, useRef, useState } from "react";
import { toPng } from "html-to-image";
import {
  AlertTriangle,
  BookOpen,
  CheckCircle2,
  Download,
  MapPin,
  MessageCircle,
  Recycle,
  Sparkles,
  Sprout,
  Trash2,
} from "lucide-react";
import { CategoryBadge } from "./CategoryBadge";
import { ItemIllustration, resolveSpecificItemKey } from "./ItemIllustrations";
import { MaterialIcon } from "./MaterialIcons";
import { getCategoryStyle } from "../utils/imageAndMeta";
import { useLanguage } from "../context/LanguageContext";

function resolveMaterialKey(material = "", category = "") {
  const m = `${material} ${category}`.toLowerCase();
  if (m.includes("e-waste") || m.includes("electronic") || m.includes("battery") || m.includes("hazard")) return "electronic";
  if (m.includes("plastic") || m.includes("pet") || m.includes("hdpe") || m.includes("ldpe")) return "plastic";
  if (m.includes("paper") || m.includes("cardboard")) return "paper";
  if (m.includes("metal") || m.includes("aluminum") || m.includes("steel") || m.includes("tin")) return "metal";
  if (m.includes("glass")) return "glass";
  if (m.includes("organic") || m.includes("bio") || m.includes("food") || m.includes("compost")) return "organic";
  return "plastic";
}

function ConfidenceRing({ value, color, label }) {
  const pct = Math.round((value || 0.75) * 100);
  const r = 24;
  const circ = 2 * Math.PI * r;
  const offset = circ * (1 - pct / 100);

  return (
    <div className="relative flex h-16 w-16 shrink-0 items-center justify-center rounded-full bg-white shadow-sm ring-1 ring-slate-100">
      <svg className="h-16 w-16 -rotate-90" viewBox="0 0 60 60">
        <circle cx="30" cy="30" r={r} fill="none" stroke="#e2e8f0" strokeWidth="5" />
        <circle
          cx="30"
          cy="30"
          r={r}
          fill="none"
          stroke={color}
          strokeWidth="5"
          strokeLinecap="round"
          strokeDasharray={circ}
          strokeDashoffset={offset}
          className="transition-all duration-700"
        />
      </svg>
      <div className="absolute text-center">
        <span className="block text-sm font-extrabold leading-none text-slate-900">{pct}%</span>
        <span className="block text-[8px] font-bold uppercase tracking-wider text-slate-400">
          {label}
        </span>
      </div>
    </div>
  );
}

function localizeSourceLabel(src, t) {
  const path = String(src?.source || "").toLowerCase();
  if (path.includes("plastic")) return t.guide_plastic_title;
  if (path.includes("paper")) return t.guide_paper_title;
  if (path.includes("metal")) return t.guide_metal_title;
  if (path.includes("glass")) return t.guide_glass_title;
  if (path.includes("organic")) return t.guide_organic_title;
  if (path.includes("ewaste") || path.includes("hazardous")) return t.guide_electronic_title;
  if (path.includes("compost")) return t.subCompost;
  if (path.includes("reuse")) return t.subReuse;
  if (path.includes("categories")) return t.trustRag;
  return src?.section || t.subGuides;
}

function CroppedItemThumb({ src, bbox, polygon, itemName, material, category, isEwaste, visualType, color }) {
  const [thumbUrl, setThumbUrl] = useState(null);

  useEffect(() => {
    setThumbUrl(null);
    // Only perform real pixel crops when an exact polygon mask exists (from Roboflow segmentation).
    // Approximate LLM boxes can drift onto nearby objects (e.g., showing a knife for "Eggshells"),
    // so without a real mask we display our crisp matching color-aware ItemIllustration instead!
    const hasPoly = Array.isArray(polygon) && polygon.length >= 3;
    if (!src || !hasPoly) return;

    const xs = polygon.map((p) => p[0]);
    const ys = polygon.map((p) => p[1]);
    const x1 = Math.min(...xs);
    const x2 = Math.max(...xs);
    const y1 = Math.min(...ys);
    const y2 = Math.max(...ys);
    const bw = x2 - x1;
    const bh = y2 - y1;
    if (bw < 5 || bh < 5 || bw > 88 || bh > 88) return;

    let cancelled = false;
    const img = new Image();
    img.crossOrigin = "anonymous";
    img.onload = () => {
      if (cancelled) return;
      try {
        const iw = img.naturalWidth || img.width;
        const ih = img.naturalHeight || img.height;
        if (!iw || !ih) return;
        const padX = Math.max(1.5, bw * 0.08);
        const padY = Math.max(1.5, bh * 0.08);
        const sx = Math.max(0, ((x1 - padX) / 100) * iw);
        const sy = Math.max(0, ((y1 - padY) / 100) * ih);
        const sw = Math.min(iw - sx, ((bw + padX * 2) / 100) * iw);
        const sh = Math.min(ih - sy, ((bh + padY * 2) / 100) * ih);
        if (sw < 16 || sh < 16) return;

        const canvas = document.createElement("canvas");
        canvas.width = 200;
        canvas.height = 140;
        const ctx = canvas.getContext("2d");
        if (!ctx) return;
        ctx.fillStyle = "#ffffff";
        ctx.fillRect(0, 0, canvas.width, canvas.height);

        const scale = Math.min((canvas.width - 12) / sw, (canvas.height - 12) / sh);
        const dw = sw * scale;
        const dh = sh * scale;
        const dx = (canvas.width - dw) / 2;
        const dy = (canvas.height - dh) / 2;

        ctx.save();
        if (hasPoly) {
          ctx.beginPath();
          polygon.forEach(([px, py], idx) => {
            const ox = dx + (((px / 100) * iw - sx) / sw) * dw;
            const oy = dy + (((py / 100) * ih - sy) / sh) * dh;
            if (idx === 0) ctx.moveTo(ox, oy);
            else ctx.lineTo(ox, oy);
          });
          ctx.closePath();
          ctx.clip();
        }
        ctx.drawImage(img, sx, sy, sw, sh, dx, dy, dw, dh);
        ctx.restore();
        setThumbUrl(canvas.toDataURL("image/png"));
      } catch {
        setThumbUrl(null);
      }
    };
    img.src = src;
    return () => {
      cancelled = true;
    };
  }, [src, bbox, polygon]);

  if (thumbUrl) {
    return (
      <div
        className="relative flex h-28 w-full items-center justify-center overflow-hidden rounded-xl bg-white p-1 ring-1 ring-slate-200/80"
      >
        <img src={thumbUrl} alt={itemName || ""} className="h-full w-full object-contain drop-shadow-sm" />
      </div>
    );
  }

  const specificKey = visualType || resolveSpecificItemKey(itemName, material, category, isEwaste);

  return (
    <div
      className="flex h-28 w-full items-center justify-center rounded-xl bg-gradient-to-b from-slate-50/90 via-white to-slate-50/70 p-2 shadow-[inset_0_1px_4px_rgba(15,23,42,0.05)] ring-1 ring-slate-200/70"
    >
      <ItemIllustration
        itemKey={specificKey}
        itemName={itemName}
        className="h-[88px] w-[106px] drop-shadow-[0_6px_10px_rgba(15,23,42,0.12)] transition-transform duration-300 group-hover:scale-105"
      />
    </div>
  );
}

const GROUP_META = {
  plastic: { color: "#EC4899", border: "#F472B6", bg: "#FDF2F8" },
  organic: { color: "#16A34A", border: "#4ADE80", bg: "#F0FDF4" },
  metal: { color: "#2563EB", border: "#60A5FA", bg: "#EFF6FF" },
  paper: { color: "#7C3AED", border: "#A78BFA", bg: "#F5F3FF" },
  glass: { color: "#EA580C", border: "#FB923C", bg: "#FFF7ED" },
  electronic: { color: "#D97706", border: "#FBBF24", bg: "#FFFBEB" },
  hazardous: { color: "#DC2626", border: "#F87171", bg: "#FEF2F2" },
  other: { color: "#475569", border: "#94A3B8", bg: "#F8FAFC" },
};

function resolveGroupKey(item) {
  // Primary source of truth: structured AI `material_group` (works accurately across ALL 5 languages!)
  const aiGroup = String(item.material_group || "").trim().toLowerCase();
  if (aiGroup && GROUP_META[aiGroup]) {
    return aiGroup;
  }

  const cat = String(item.category || "").toLowerCase();
  const mat = String(item.material || "").toLowerCase();
  const name = String(item.item_name || "").toLowerCase();
  const both = `${mat} ${name}`;

  // 1. Strict safety categories first
  if (cat === "electronic" || item.is_ewaste || /\b(battery|batteries|charger|cable|bulb|cfl|led|pcb|phone|earbud|e-waste|electronic)\b/.test(both)) {
    return "electronic";
  }
  if (cat === "hazardous" || /\b(syringe|needle|medicine|tablet|acid|paint|pesticide|bleach|chemical|lighter|aerosol|medical)\b/.test(both)) {
    return "hazardous";
  }

  // 2. If backend classified it as biodegradable food/plant waste (unless explicitly a paper/cardboard item), keep it in Organic!
  const isFoodOrBakery = /\b(bread|loaf|loaves|rolls?|bun|cake|biscuit|rice|curry|vegetable|vegetables|fruit|fruits|banana|apple|orange|lemon|tomato|tomatoes|onion|onions|cabbage|lettuce|eggplant|pepper|peppers|zucchini|cucumber|celery|food scrap|food waste|leftover|peel|peels|tea|coffee|eggshell|egg shell|flower|leaf|leaves)\b/.test(name);
  if (
    (cat === "biodegradable" && !/\b(paper|cardboard|newspaper|bag|bags|box|carton)\b/.test(mat)) ||
    (isFoodOrBakery && !/\b(can|cans|tin|bottle|wrapper|packet|container|box|bag|cup)\b/.test(name))
  ) {
    return "organic";
  }

  // 3. Check PAPER & PAPER BAGS BEFORE generic "bag" (strict word boundaries — NO bare "roll" matching "bread rolls"!)
  if (/\b(paper bag|kraft|brown bag|paper|cardboard|newspaper|carton|corrugated|paper roll|cardboard roll|toilet roll|paper tube|tissue|napkin)\b/.test(both) && !/\bplastic\b/.test(both)) {
    return "paper";
  }

  // 4. Plastic & multi-layer wrappers BEFORE "foil"
  if (/\b(wrapper|wrappers|chips|snack|sachet|candy|chocolate|biscuit wrapper|lays|kurkure|plastic|pet|hdpe|ldpe|polythene|trash bag|garbage bag|bag|bags|cover|covers|pouch|cutlery|straw|straws|bottle|bottles|caps|container|containers|cup|cups)\b/.test(both) && !/\b(glass|amber bottle|paper)\b/.test(both)) {
    return "plastic";
  }

  // 5. Metal (strict word boundaries — NO bare "tin" matching "tiny"!)
  if (/\b(metal|aluminum|aluminium|steel|tin|foil|soda can|beverage can|can|cans)\b/.test(both)) {
    return "metal";
  }

  // 6. Glass
  if (/\b(glass|mirror|amber bottle)\b/.test(both)) {
    return "glass";
  }

  // 7. Organic fallback
  if (cat === "biodegradable" || /\b(organic|biodegradable|compost)\b/.test(both)) {
    return "organic";
  }

  return "other";
}

function VisualWasteMap({ items, previewUrl, selectedIdx, onSelect, t }) {
  const boardRef = useRef(null);
  const [downloading, setDownloading] = useState(false);

  const handleCardClick = (idx) => {
    onSelect(idx);
    const el = document.getElementById(`eco-item-${idx}`);
    if (el && typeof el.scrollIntoView === "function") {
      el.scrollIntoView({ behavior: "smooth", block: "center" });
    }
  };

  const handleDownloadBoard = async () => {
    if (!boardRef.current || downloading) return;
    setDownloading(true);
    try {
      const dataUrl = await toPng(boardRef.current, { pixelRatio: 2, cacheBust: true, backgroundColor: "#ffffff" });
      const link = document.createElement("a");
      link.download = `ecolens-waste-segregation-${Date.now()}.png`;
      link.href = dataUrl;
      link.click();
    } catch {
      // ignore download error gracefully
    } finally {
      setDownloading(false);
    }
  };

  // Group items by Waste Category / Material (just like the reference infographic!)
  const grouped = {};
  items.forEach((item, idx) => {
    const gk = resolveGroupKey(item);
    if (!grouped[gk]) grouped[gk] = [];
    grouped[gk].push({ item, idx });
  });
  const groupOrder = ["plastic", "metal", "paper", "glass", "organic", "electronic", "hazardous", "other"];
  const activeGroups = groupOrder.filter((g) => grouped[g]?.length > 0);

  return (
    <section className="space-y-4">
      {/* Downloadable Category-Grouped Segregation Infographic Board */}
      <div
        ref={boardRef}
        className="eco-card animate-fade-up overflow-hidden border-2 border-slate-200/80 bg-white p-4 shadow-lg sm:p-6"
      >
        {/* Top Navy Pill Banner + Download Button */}
        <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
          <div className="mx-auto inline-flex items-center gap-2 rounded-full bg-[#0B2E6F] px-5 py-2 text-center text-sm font-extrabold tracking-tight text-white shadow-md sm:text-lg">
            <Sparkles className="h-4 w-4 shrink-0 text-emerald-300" />
            <span>{t.boardTitle}</span>
          </div>
          <button
            type="button"
            onClick={handleDownloadBoard}
            disabled={downloading}
            className="inline-flex items-center gap-1.5 rounded-full border border-emerald-200 bg-emerald-50 px-3.5 py-1.5 text-xs font-bold text-emerald-900 shadow-sm transition hover:bg-emerald-100 disabled:opacity-60"
          >
            <Download className="h-3.5 w-3.5" />
            <span>{t.downloadBoardBtn}</span>
          </button>
        </div>

        {/* TOP ANNOTATED PHOTO — Color-Coded Numbered Dots directly on detected items! */}
        {previewUrl && (
          <div className="mb-5 rounded-2xl border border-slate-200/90 bg-gradient-to-b from-slate-50 to-white p-3 sm:p-4">
            <div className="mb-2.5 flex flex-wrap items-center justify-between gap-2">
              <span className="inline-flex items-center gap-1.5 text-xs font-extrabold text-emerald-950">
                <MapPin className="h-3.5 w-3.5 text-emerald-600" />
                {t.visualMapTitle} ({items.length})
              </span>
              {/* Color Legend matching the exact dot colors on the photo */}
              <div className="flex flex-wrap items-center gap-1.5">
                {activeGroups.map((gk) => {
                  const gm = GROUP_META[gk] || GROUP_META.other;
                  return (
                    <span
                      key={`leg-${gk}`}
                      className="inline-flex items-center gap-1 rounded-full border border-slate-200 bg-white px-2 py-0.5 text-[10px] font-bold text-slate-700 shadow-sm"
                    >
                      <span
                        className="h-2.5 w-2.5 rounded-full ring-1 ring-white shadow-sm"
                        style={{ backgroundColor: gm.color }}
                      />
                      {t[`grp_${gk}`] || gk} ({grouped[gk].length})
                    </span>
                  );
                })}
              </div>
            </div>

            <div className="relative mx-auto w-fit max-w-full overflow-hidden rounded-xl border border-emerald-950/10 bg-white shadow-md">
              <img
                src={previewUrl}
                alt="Uploaded waste photo with category masks and dots"
                className="block max-h-[460px] w-auto max-w-full object-contain"
              />

              {/* Translucent color-coded visual masking overlay:
                  - Exact Roboflow polygon mask (<polygon>) when available
                  - Crisp translucent rounded box mask (<rect>) for Vision-localized items like Organic waste, Glass, Paper, or E-Waste that TACO doesn't segment! */}
              {items.some(
                (it) =>
                  (Array.isArray(it.polygon) && it.polygon.length >= 3) ||
                  (Array.isArray(it.bbox) && it.bbox.length === 4)
              ) && (
                <svg
                  viewBox="0 0 100 100"
                  preserveAspectRatio="none"
                  className="pointer-events-none absolute inset-0 h-full w-full"
                >
                  {items.map((item, idx) => {
                    const gk = resolveGroupKey(item);
                    const gm = GROUP_META[gk] || GROUP_META.other;
                    const active = selectedIdx === idx;
                    const dimmed = selectedIdx !== null && !active;

                    if (Array.isArray(item.polygon) && item.polygon.length >= 3) {
                      const pts = item.polygon.map(([px, py]) => `${px},${py}`).join(" ");
                      return (
                        <polygon
                          key={`poly-${idx}`}
                          points={pts}
                          fill={gm.color}
                          fillOpacity={dimmed ? 0.1 : active ? 0.5 : 0.3}
                          stroke={active ? "#ffffff" : gm.color}
                          strokeWidth={active ? 1.0 : 0.65}
                          strokeLinejoin="round"
                          onClick={() => handleCardClick(idx)}
                          onMouseEnter={() => onSelect(idx)}
                          onMouseLeave={() => onSelect(null)}
                          className="pointer-events-auto cursor-pointer transition-all duration-200"
                        />
                      );
                    }

                    // Vision-localized translucent rounded highlight mask (especially for Organic / Glass / E-Waste!)
                    if (Array.isArray(item.bbox) && item.bbox.length === 4) {
                      const [x1, y1, x2, y2] = item.bbox;
                      const bw = x2 - x1;
                      const bh = y2 - y1;
                      const areaPct = (bw * bh) / 10000;
                      if (bw >= 5 && bh >= 5 && (items.length === 1 || areaPct <= 0.58)) {
                        return (
                          <rect
                            key={`rect-${idx}`}
                            x={x1}
                            y={y1}
                            width={bw}
                            height={bh}
                            rx="2.5"
                            ry="2.5"
                            fill={gm.color}
                            fillOpacity={dimmed ? 0.06 : active ? 0.36 : 0.2}
                            stroke={active ? "#ffffff" : gm.color}
                            strokeWidth={active ? 0.9 : 0.55}
                            strokeDasharray="2.2 1.2"
                            onClick={() => handleCardClick(idx)}
                            onMouseEnter={() => onSelect(idx)}
                            onMouseLeave={() => onSelect(null)}
                            className="pointer-events-auto cursor-pointer transition-all duration-200"
                          />
                        );
                      }
                    }
                    return null;
                  })}
                </svg>
              )}

              {(() => {
                const anyMask = items.some(
                  (it) =>
                    (Array.isArray(it.polygon) && it.polygon.length >= 3) ||
                    (Array.isArray(it.bbox) && it.bbox.length === 4)
                );
                const placed = [];
                return items.map((item, idx) => {
                  const gk = resolveGroupKey(item);
                  const gm = GROUP_META[gk] || GROUP_META.other;
                  const st = getCategoryStyle(item.category);
                  const active = selectedIdx === idx;
                  const dimmed = selectedIdx !== null && !active;
                  const hasPoly = Array.isArray(item.polygon) && item.polygon.length >= 3;

                  let cx = null;
                  let cy = null;
                  if (Array.isArray(item.point) && item.point.length === 2) {
                    [cx, cy] = item.point;
                  } else if (Array.isArray(item.bbox) && item.bbox.length === 4) {
                    cx = (item.bbox[0] + item.bbox[2]) / 2;
                    cy = (item.bbox[1] + item.bbox[3]) / 2;
                  }
                  if (cx === null || cy === null) return null;

                  // Keep pills strictly inside the visible frame (prevents edge clipping!)
                  const xPad = anyMask ? 14 : 6;
                  const yPad = 7;
                  cx = Math.max(xPad, Math.min(100 - xPad, cx));
                  cy = Math.max(yPad, Math.min(100 - yPad, cy));

                  // Gentle collision nudge so overlapping pills never stack invisibly on top of each other
                  for (let attempt = 0; attempt < 4; attempt++) {
                    const hit = placed.some(
                      (p) => Math.abs(p.x - cx) < (anyMask ? 16 : 8) && Math.abs(p.y - cy) < 7
                    );
                    if (!hit) break;
                    cy = cy + 8 <= 100 - yPad ? cy + 8 : Math.max(yPad, cy - 8);
                  }
                  placed.push({ x: cx, y: cy });

                  return (
                    <button
                      key={`dot-${idx}`}
                      type="button"
                      onClick={() => handleCardClick(idx)}
                      onMouseEnter={() => onSelect(idx)}
                      onMouseLeave={() => onSelect(null)}
                      title={`${idx + 1}. ${item.item_name} • ${t[`grp_${gk}`] || gk} (${t[`cat_${item.category}`] || st.label})`}
                      style={{
                        left: `${cx}%`,
                        top: `${cy}%`,
                        backgroundColor: gm.color,
                        opacity: dimmed ? 0.35 : 1,
                      }}
                      className={`absolute -translate-x-1/2 -translate-y-1/2 flex items-center justify-center font-extrabold text-white shadow-[0_3px_12px_rgba(0,0,0,0.45)] ring-2 ring-white transition-all duration-200 hover:scale-110 focus:outline-none ${
                        hasPoly
                          ? "gap-1 rounded-md px-1.5 py-0.5 text-[10px]"
                          : anyMask
                          ? "gap-1 rounded-full px-2 py-0.5 text-[10px]"
                          : "h-7 w-7 rounded-full text-xs"
                      } ${active ? "z-30 scale-115 ring-4 ring-white" : "z-20"}`}
                    >
                      <span>{idx + 1}</span>
                      {anyMask ? (
                        <span className="max-w-[92px] truncate font-bold leading-none">
                          {item.item_name}
                        </span>
                      ) : null}
                    </button>
                  );
                });
              })()}
            </div>
            {/* Compact Numbered Color-Dot Index with Exact Item Names */}
            <div className="mt-3 flex flex-wrap justify-center gap-1.5">
              {items.map((item, idx) => {
                const gk = resolveGroupKey(item);
                const gm = GROUP_META[gk] || GROUP_META.other;
                const active = selectedIdx === idx;
                return (
                  <button
                    key={`chip-${idx}`}
                    type="button"
                    onClick={() => handleCardClick(idx)}
                    onMouseEnter={() => onSelect(idx)}
                    onMouseLeave={() => onSelect(null)}
                    style={
                      active
                        ? { borderColor: gm.color, backgroundColor: `${gm.color}18` }
                        : { borderColor: `${gm.color}45` }
                    }
                    className="inline-flex items-center gap-1.5 rounded-full border bg-white px-2.5 py-1 text-[11px] font-bold text-slate-800 shadow-sm transition hover:-translate-y-0.5 hover:shadow"
                  >
                    <span
                      style={{ backgroundColor: gm.color }}
                      className="flex h-4 w-4 shrink-0 items-center justify-center rounded-full text-[9px] font-extrabold text-white"
                    >
                      {idx + 1}
                    </span>
                    <span className="max-w-[160px] truncate">{item.item_name}</span>
                  </button>
                );
              })}
            </div>
            <p className="mt-2 text-center text-[10px] font-medium text-slate-500">
              {t.clickToHighlight}
            </p>
          </div>
        )}

        {/* Category-Grouped Colored Boxes — smart balanced widths with ZERO empty white space! */}
        <div className="grid items-start gap-4 md:grid-cols-2">
          {activeGroups.map((gk) => {
            const gm = GROUP_META[gk] || GROUP_META.other;
            const entries = grouped[gk];
            const isLarge = entries.length >= 3 || activeGroups.length === 1;
            const innerGrid =
              entries.length === 1
                ? "grid-cols-1"
                : entries.length === 2
                ? "grid-cols-1 sm:grid-cols-2"
                : entries.length === 3
                ? "grid-cols-1 sm:grid-cols-3"
                : entries.length === 4
                ? "grid-cols-2 lg:grid-cols-4"
                : entries.length === 5
                ? "grid-cols-2 sm:grid-cols-3 lg:grid-cols-5"
                : entries.length === 6
                ? "grid-cols-2 sm:grid-cols-3"
                : "grid-cols-2 sm:grid-cols-3 lg:grid-cols-4";
            return (
              <div
                key={gk}
                className={`overflow-hidden rounded-[1.5rem] border-[2.5px] bg-white shadow-sm ${
                  isLarge ? "md:col-span-2" : ""
                }`}
                style={{ borderColor: gm.color }}
              >
                {/* Solid Colored Pill Header */}
                <div
                  className="flex items-center justify-between px-4 py-2 text-white"
                  style={{ backgroundColor: gm.color }}
                >
                  <h4 className="text-sm font-extrabold tracking-tight sm:text-base">
                    {t[`grp_${gk}`] || gk}
                  </h4>
                  <span className="rounded-full bg-white/25 px-2.5 py-0.5 text-xs font-bold">
                    {entries.length}
                  </span>
                </div>

                {/* Evenly-aligned item cards inside the Category Box */}
                <div className={`grid gap-3 p-3.5 ${innerGrid}`}>
                  {entries.map(({ item, idx }) => {
                    const st = getCategoryStyle(item.category);
                    const active = selectedIdx === idx;
                    const shortBin = String(item.bin_label || t[`cat_${item.category}`] || st.label)
                      .split("(")[0]
                      .trim();
                    return (
                      <button
                        key={`g-item-${idx}`}
                        type="button"
                        onClick={() => handleCardClick(idx)}
                        onMouseEnter={() => onSelect(idx)}
                        onMouseLeave={() => onSelect(null)}
                        className={`group flex h-full flex-col overflow-hidden rounded-xl border bg-white p-2.5 text-left transition hover:-translate-y-0.5 hover:shadow-md focus:outline-none ${
                          active ? "ring-2 shadow-md" : "border-slate-200/80"
                        }`}
                        style={active ? { borderColor: gm.color, boxShadow: `0 0 0 2px ${gm.color}40` } : undefined}
                      >
                        <div className="relative w-full">
                          <CroppedItemThumb
                            src={previewUrl}
                            bbox={item.bbox}
                            polygon={item.polygon}
                            itemName={item.item_name}
                            material={item.material}
                            category={item.category}
                            isEwaste={item.is_ewaste}
                            visualType={item.visual_type}
                            color={gm.color}
                          />
                          <span
                            style={{ backgroundColor: gm.color }}
                            className="absolute left-1.5 top-1.5 flex h-6 w-6 items-center justify-center rounded-full text-[11px] font-extrabold text-white shadow ring-2 ring-white"
                          >
                            {idx + 1}
                          </span>
                        </div>
                        <p className="mt-2.5 line-clamp-2 text-xs font-extrabold leading-snug text-slate-900">
                          {item.item_name}
                        </p>
                        <span
                          title={item.bin_label}
                          className="mt-1.5 inline-flex w-fit max-w-full items-center gap-1 truncate rounded-full px-2.5 py-0.5 text-[10px] font-bold text-white"
                          style={{ backgroundColor: st.color }}
                        >
                          {shortBin}
                        </span>
                        <div className="mt-2 flex-1 space-y-1 border-t border-slate-100 pt-2 text-[10.5px] leading-snug text-slate-600">
                          <p className="line-clamp-2">
                            <strong className="text-slate-800">{t.disposeShort}:</strong>{" "}
                            {item.disposal_steps?.[0] || item.explanation}
                          </p>
                          {(item.recycling_reuse_tips?.[0] || item.waste_reduction_tip) && (
                            <p className="line-clamp-2">
                              <strong className="text-emerald-800">{t.recycleShort}:</strong>{" "}
                              {item.recycling_reuse_tips?.[0] || item.waste_reduction_tip}
                            </p>
                          )}
                        </div>
                      </button>
                    );
                  })}
                </div>
              </div>
            );
          })}
        </div>
      </div>
    </section>
  );
}

export function ResultCard({ result, previewUrl, onAskChat }) {
  const { t } = useLanguage();
  const [selectedIdx, setSelectedIdx] = useState(null);
  if (!result) return null;

  if (result.needs_retake) {
    return (
      <div className="eco-card animate-fade-up border border-amber-200 bg-gradient-to-br from-amber-50 to-orange-50/70 p-7 text-center">
        <div className="mx-auto mb-3 flex h-14 w-14 items-center justify-center rounded-2xl bg-amber-100 text-amber-600">
          <AlertTriangle className="h-7 w-7" />
        </div>
        <h3 className="text-lg font-extrabold text-amber-950">{t.retakeTitle}</h3>
        <p className="mx-auto mt-1 max-w-md text-sm text-amber-900/80">
          {result.retake_message || t.retakeDefault}
        </p>
      </div>
    );
  }

  return (
    <div className="space-y-5">
      {(result.quality_warnings || []).length > 0 && (
        <div
          role="status"
          className="eco-card mx-auto max-w-3xl border border-amber-200 bg-amber-50/70 px-4 py-3 text-xs text-amber-900"
        >
          <p className="font-extrabold uppercase tracking-wider text-amber-700">
            {t.qualityNote || "Photo quality note"}
          </p>
          <ul className="mt-1 list-disc space-y-0.5 pl-4">
            {result.quality_warnings.map((w, i) => (
              <li key={i}>{w}</li>
            ))}
          </ul>
        </div>
      )}
      {result.input_type === "image" && result.items.length >= 1 && (
        <VisualWasteMap
          items={result.items}
          previewUrl={previewUrl}
          selectedIdx={selectedIdx}
          onSelect={setSelectedIdx}
          t={t}
        />
      )}

      {result.items.map((item, idx) => {
        const style = getCategoryStyle(item.category);
        const isSelected = selectedIdx === idx;
        return (
          <article
            id={`eco-item-${idx}`}
            key={`${item.item_name}-${idx}`}
            style={{ animationDelay: `${idx * 70}ms` }}
            className={`eco-card mx-auto max-w-3xl scroll-mt-24 animate-fade-up overflow-hidden ring-1 transition-all ${
              isSelected ? "ring-2 ring-emerald-500 shadow-lg" : style.ring
            }`}
          >
            {/* Soft colored hero header band */}
            <div
              className={`border-b border-slate-100/80 bg-gradient-to-r from-white via-white to-slate-50/50 px-5 py-5 sm:px-7`}
              style={{
                borderTop: `4px solid ${style.color}`,
              }}
            >
              <div className="flex flex-wrap items-center justify-between gap-4">
                <div className="flex min-w-0 flex-1 items-start gap-4">
                  <MaterialIcon
                    material={resolveMaterialKey(item.material, item.category)}
                    className="hidden h-16 w-16 shrink-0 drop-shadow-sm sm:block"
                  />
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <CategoryBadge category={item.category} size="lg" />
                      <span className="eco-pill border border-slate-200 bg-white text-slate-600 capitalize">
                        {t[`mat_${String(item.material || "").toLowerCase().replace(/[^a-z]/g, "")}`] ||
                          item.material}
                      </span>
                      {item.is_ewaste && (
                        <span className="eco-pill bg-amber-100 text-amber-900 ring-1 ring-amber-300/60">
                          ⚡ {t.eWastePill}
                        </span>
                      )}
                      {item.confidence_level && (
                        <span
                          className="eco-pill border border-slate-200 bg-white text-slate-600 capitalize"
                          title={`Model confidence level: ${item.confidence_level}. Uncertainty: ${Math.round((item.uncertainty ?? 1 - item.confidence) * 100)}%.`}
                        >
                          {item.confidence_level} confidence
                        </span>
                      )}
                    </div>
                    <h3 className="mt-3 text-2xl font-extrabold tracking-tight text-slate-900 sm:text-[1.7rem]">
                      {item.item_name}
                    </h3>
                    <p className="mt-1 inline-flex items-center gap-1.5 text-sm font-semibold" style={{ color: style.color }}>
                      <span
                        className="h-2 w-2 rounded-full"
                        style={{ backgroundColor: style.color }}
                      />
                      {item.bin_label}
                    </p>
                  </div>
                </div>

                <ConfidenceRing value={item.confidence} color={style.color} label={t.match} />
              </div>
            </div>

            <div className="p-5 sm:p-7">
              {/* Forced Safety Warning */}
              {item.safety_warning && (
                <div className="mb-4 flex items-start gap-3 rounded-2xl border border-rose-200 border-l-4 border-l-rose-500 bg-gradient-to-r from-rose-50 to-amber-50/40 px-4 py-3.5 text-rose-950">
                  <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-rose-600" />
                  <div>
                    <p className="text-[11px] font-extrabold uppercase tracking-wider text-rose-700">
                      {t.safetyWarning}
                    </p>
                    <p className="mt-0.5 text-sm leading-relaxed">{item.safety_warning}</p>
                  </div>
                </div>
              )}

              {/* Uncertainty review prompt */}
              {item.is_uncertain && (
                <div
                  role="status"
                  className="mb-4 rounded-2xl border border-amber-200/80 bg-amber-50/70 px-4 py-2.5 text-xs font-medium text-amber-900"
                >
                  {t.lowConfidenceReview ||
                    "Low confidence: please check this item and the bin label before disposal."}
                </div>
              )}

              {/* Contamination Note */}
              {item.contamination_note && (
                <div className="mb-4 rounded-2xl border border-amber-200/80 bg-amber-50/75 px-4 py-2.5 text-xs font-medium text-amber-900">
                  <span className="font-bold">{t.conditionNote}</span> {item.contamination_note}
                </div>
              )}

              <p className="text-sm leading-relaxed text-slate-700 sm:text-[15px]">
                {item.explanation}
              </p>

              {/* Steps & Reuse Grid */}
              <div className="mt-5 grid gap-4 md:grid-cols-2">
                <div className="rounded-2xl border border-slate-200/70 bg-gradient-to-br from-slate-50 to-white p-4">
                  <h4 className="mb-3 flex items-center gap-2 text-xs font-extrabold uppercase tracking-wider text-slate-700">
                    <span className="flex h-6 w-6 items-center justify-center rounded-lg bg-emerald-100 text-emerald-700">
                      <CheckCircle2 className="h-3.5 w-3.5" />
                    </span>
                    {t.howDispose}
                  </h4>
                  <ol className="space-y-2.5 text-sm text-slate-700">
                    {(item.disposal_steps || []).map((step, i) => (
                      <li key={i} className="flex gap-2.5">
                        <span className="mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-emerald-600 text-[10px] font-bold text-white">
                          {i + 1}
                        </span>
                        <span className="leading-snug">{step}</span>
                      </li>
                    ))}
                  </ol>
                </div>

                <div className="rounded-2xl border border-emerald-200/70 bg-gradient-to-br from-emerald-50/70 via-teal-50/40 to-white p-4">
                  <h4 className="mb-3 flex items-center gap-2 text-xs font-extrabold uppercase tracking-wider text-emerald-900">
                    <span className="flex h-6 w-6 items-center justify-center rounded-lg bg-emerald-600 text-white">
                      <Sparkles className="h-3.5 w-3.5" />
                    </span>
                    {t.recycleReuse}
                  </h4>
                  <ul className="space-y-2 text-sm text-slate-700">
                    {(item.recycling_reuse_tips || []).map((tip, i) => (
                      <li key={i} className="flex gap-2">
                        <span className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-emerald-500" />
                        <span className="leading-snug">{tip}</span>
                      </li>
                    ))}
                  </ul>
                  {item.waste_reduction_tip && (
                    <div className="mt-3.5 flex items-start gap-2 rounded-xl border border-emerald-200/70 bg-white/90 px-3 py-2 text-xs text-emerald-950 shadow-sm">
                      <Sprout className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-600" />
                      <span>
                        <strong>{t.reduceTip}</strong> {item.waste_reduction_tip}
                      </span>
                    </div>
                  )}
                </div>
              </div>

              {/* Footer RAG Chips + Ask Chat CTA */}
              {idx === 0 && (
                <div className="mt-5 flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 pt-4">
                  <div className="flex flex-wrap items-center gap-1.5">
                    {(result.rag_sources || []).slice(0, 3).map((src, sIdx) => (
                      <span
                        key={sIdx}
                        title={src.source_url ? `${src.excerpt}\nSource: ${src.organization || src.title || src.source} (${src.source_url})` : src.excerpt}
                        className="inline-flex items-center gap-1 rounded-full border border-slate-200/80 bg-slate-50 px-2.5 py-1 text-[11px] font-medium text-slate-600"
                      >
                        <BookOpen className="h-3 w-3 text-emerald-600" />
                        {localizeSourceLabel(src, t)}
                      </span>
                    ))}
                  </div>
                  {onAskChat && (
                    <button
                      onClick={() => onAskChat({ id: result.id, name: item.item_name })}
                      className="eco-btn-primary py-2 text-xs"
                    >
                      <MessageCircle className="h-4 w-4" />
                      {t.askChat}
                    </button>
                  )}
                </div>
              )}
            </div>
          </article>
        );
      })}
    </div>
  );
}
