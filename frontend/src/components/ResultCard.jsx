import { useEffect, useState } from "react";
import {
  AlertTriangle,
  BookOpen,
  CheckCircle2,
  MapPin,
  MessageCircle,
  Recycle,
  Sparkles,
  Sprout,
  Trash2,
} from "lucide-react";
import { CategoryBadge } from "./CategoryBadge";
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

function CroppedItemThumb({ src, bbox, material, category, color }) {
  const [thumbUrl, setThumbUrl] = useState(null);

  useEffect(() => {
    setThumbUrl(null);
    if (!src || !Array.isArray(bbox) || bbox.length !== 4) return;
    const [x1, y1, x2, y2] = bbox;
    if (x2 <= x1 + 2 || y2 <= y1 + 2) return;

    let cancelled = false;
    const img = new Image();
    img.crossOrigin = "anonymous";
    img.onload = () => {
      if (cancelled) return;
      try {
        const iw = img.naturalWidth || img.width;
        const ih = img.naturalHeight || img.height;
        if (!iw || !ih) return;
        // Slight padding so cropped item looks natural and framed
        const padX = Math.max(2, (x2 - x1) * 0.08);
        const padY = Math.max(2, (y2 - y1) * 0.08);
        const sx = Math.max(0, ((x1 - padX) / 100) * iw);
        const sy = Math.max(0, ((y1 - padY) / 100) * ih);
        const sw = Math.min(iw - sx, ((x2 - x1 + padX * 2) / 100) * iw);
        const sh = Math.min(ih - sy, ((y2 - y1 + padY * 2) / 100) * ih);
        if (sw < 16 || sh < 16) return;

        const canvas = document.createElement("canvas");
        canvas.width = 160;
        canvas.height = 120;
        const ctx = canvas.getContext("2d");
        if (!ctx) return;
        ctx.fillStyle = "#f8fafc";
        ctx.fillRect(0, 0, canvas.width, canvas.height);

        // Aspect-fit crop nicely centered
        const scale = Math.min(canvas.width / sw, canvas.height / sh);
        const dw = sw * scale;
        const dh = sh * scale;
        ctx.drawImage(img, sx, sy, sw, sh, (canvas.width - dw) / 2, (canvas.height - dh) / 2, dw, dh);
        setThumbUrl(canvas.toDataURL("image/jpeg", 0.85));
      } catch {
        setThumbUrl(null);
      }
    };
    img.src = src;
    return () => {
      cancelled = true;
    };
  }, [src, bbox]);

  if (thumbUrl) {
    return (
      <div
        className="relative h-20 w-full overflow-hidden rounded-xl border bg-slate-50"
        style={{ borderColor: `${color}35` }}
      >
        <img src={thumbUrl} alt="" className="h-full w-full object-cover" />
      </div>
    );
  }

  return (
    <div
      className="flex h-20 w-full items-center justify-center rounded-xl border bg-gradient-to-br from-slate-50 to-white"
      style={{ borderColor: `${color}30` }}
    >
      <MaterialIcon material={resolveMaterialKey(material, category)} className="h-14 w-14 drop-shadow-sm" />
    </div>
  );
}

function VisualWasteMap({ items, previewUrl, selectedIdx, onSelect, t }) {
  // Summarize counts per category
  const counts = items.reduce((acc, it) => {
    acc[it.category] = (acc[it.category] || 0) + 1;
    return acc;
  }, {});

  const handleCardClick = (idx) => {
    onSelect(idx);
    const el = document.getElementById(`eco-item-${idx}`);
    if (el && typeof el.scrollIntoView === "function") {
      el.scrollIntoView({ behavior: "smooth", block: "center" });
    }
  };

  return (
    <section className="eco-card animate-fade-up overflow-hidden border border-emerald-200/70">
      {/* Header */}
      <div className="border-b border-emerald-950/[0.06] bg-gradient-to-r from-emerald-50/80 via-white to-sky-50/60 px-5 py-4 sm:px-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-2xl bg-gradient-to-br from-emerald-600 to-teal-700 text-white shadow-sm">
              <MapPin className="h-4.5 w-4.5 h-[18px] w-[18px]" />
            </span>
            <div>
              <h3 className="text-base font-extrabold tracking-tight text-emerald-950 sm:text-lg">
                {t.visualMapTitle} ({items.length})
              </h3>
              <p className="text-[11px] text-slate-600 sm:text-xs">{t.visualMapSub}</p>
            </div>
          </div>
          <div className="flex flex-wrap gap-1.5">
            {Object.entries(counts).map(([cat, count]) => {
              const st = getCategoryStyle(cat);
              return (
                <span
                  key={cat}
                  className="inline-flex items-center gap-1.5 rounded-full border bg-white px-2.5 py-1 text-[11px] font-bold shadow-sm"
                  style={{ borderColor: `${st.color}55`, color: st.color }}
                >
                  <span className="h-2 w-2 rounded-full" style={{ backgroundColor: st.color }} />
                  {count} {t[`cat_${cat}`] || st.label}
                </span>
              );
            })}
          </div>
        </div>
      </div>

      {/* Left Photo Map + Right Color-Coded Item Breakdown Grid */}
      <div className={`grid gap-4 p-4 sm:p-5 ${previewUrl ? "lg:grid-cols-12" : ""}`}>
        {previewUrl && (
          <div className="lg:col-span-5">
            <div className="relative mx-auto overflow-hidden rounded-2xl border border-emerald-950/10 bg-slate-100 shadow-inner">
              <img
                src={previewUrl}
                alt="Analyzed waste map"
                className="block w-full max-h-[380px] object-contain"
              />
              {/* Interactive bounding-box highlights & numbered pins */}
              {items.map((item, idx) => {
                const st = getCategoryStyle(item.category);
                const active = selectedIdx === idx;
                const dimmed = selectedIdx !== null && !active;
                const hasBbox =
                  Array.isArray(item.bbox) &&
                  item.bbox.length === 4 &&
                  item.bbox[2] > item.bbox[0] &&
                  item.bbox[3] > item.bbox[1];
                if (!hasBbox) return null;
                const [x1, y1, x2, y2] = item.bbox;
                return (
                  <button
                    key={`box-${idx}`}
                    type="button"
                    onClick={() => handleCardClick(idx)}
                    title={`${idx + 1}. ${item.item_name}`}
                    style={{
                      left: `${x1}%`,
                      top: `${y1}%`,
                      width: `${Math.max(8, x2 - x1)}%`,
                      height: `${Math.max(8, y2 - y1)}%`,
                      borderColor: st.color,
                      backgroundColor: active ? `${st.color}30` : `${st.color}12`,
                      opacity: dimmed ? 0.35 : 1,
                    }}
                    className={`absolute rounded-xl border-2 transition-all duration-200 focus:outline-none ${
                      active ? "z-20 ring-2 ring-white shadow-lg" : "z-10 hover:z-20"
                    }`}
                  >
                    <span
                      style={{ backgroundColor: st.color }}
                      className="absolute -left-2 -top-2 flex h-5 w-5 items-center justify-center rounded-full text-[10px] font-extrabold text-white shadow ring-2 ring-white"
                    >
                      {idx + 1}
                    </span>
                  </button>
                );
              })}
            </div>
            <p className="mt-2 text-center text-[10px] font-medium text-slate-500">
              {t.clickToHighlight}
            </p>
          </div>
        )}

        <div className={previewUrl ? "lg:col-span-7" : ""}>
          <div className="grid gap-2.5 sm:grid-cols-2">
            {items.map((item, idx) => {
              const st = getCategoryStyle(item.category);
              const active = selectedIdx === idx;
              return (
                <button
                  key={`tile-${idx}`}
                  type="button"
                  onClick={() => handleCardClick(idx)}
                  onMouseEnter={() => onSelect(idx)}
                  onMouseLeave={() => onSelect(null)}
                  className={`group overflow-hidden rounded-2xl border bg-white text-left shadow-sm transition-all duration-200 hover:-translate-y-0.5 hover:shadow-md focus:outline-none ${
                    active ? "ring-2 shadow-md" : "border-slate-200/80"
                  }`}
                  style={active ? { borderColor: st.color, boxShadow: `0 0 0 2px ${st.color}33` } : undefined}
                >
                  {/* Solid colored category header strip */}
                  <div
                    className="flex items-center justify-between gap-2 px-3 py-1.5 text-white"
                    style={{ backgroundColor: st.color }}
                  >
                    <span className="flex min-w-0 items-center gap-1.5 text-xs font-extrabold">
                      <span className="flex h-4 w-4 shrink-0 items-center justify-center rounded-full bg-white/25 text-[10px]">
                        {idx + 1}
                      </span>
                      <span className="truncate">{item.item_name}</span>
                    </span>
                    <span className="shrink-0 rounded-full bg-white/20 px-2 py-0.5 text-[9px] font-bold uppercase tracking-wide">
                      {t[`cat_${item.category}`] || st.label}
                    </span>
                  </div>

                  {/* Cropped item image + description + disposal & recycle summary */}
                  <div className="space-y-2 p-2.5 text-[11px] leading-snug text-slate-700">
                    <CroppedItemThumb
                      src={previewUrl}
                      bbox={item.bbox}
                      material={item.material}
                      category={item.category}
                      color={st.color}
                    />
                    {item.explanation && (
                      <p className="line-clamp-2 text-[11px] leading-relaxed text-slate-600">
                        {item.explanation}
                      </p>
                    )}
                    <div className="space-y-1 border-t border-slate-100 pt-1.5">
                      <div className="flex items-start gap-1.5">
                        <Trash2 className="mt-0.5 h-3 w-3 shrink-0" style={{ color: st.color }} />
                        <p className="line-clamp-2">
                          <strong className="text-slate-900">{t.disposeShort}:</strong>{" "}
                          {item.disposal_steps?.[0] || item.bin_label}
                        </p>
                      </div>
                      <div className="flex items-start gap-1.5">
                        <Recycle className="mt-0.5 h-3 w-3 shrink-0 text-emerald-600" />
                        <p className="line-clamp-2">
                          <strong className="text-slate-900">{t.recycleShort}:</strong>{" "}
                          {item.recycling_reuse_tips?.[0] || item.waste_reduction_tip}
                        </p>
                      </div>
                    </div>
                  </div>
                </button>
              );
            })}
          </div>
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
            className={`eco-card animate-fade-up overflow-hidden ring-1 transition-all ${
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
                        title={src.excerpt}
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
