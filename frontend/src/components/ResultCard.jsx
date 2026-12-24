import {
  AlertTriangle,
  BookOpen,
  CheckCircle2,
  MessageCircle,
  Sparkles,
  Sprout,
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

export function ResultCard({ result, onAskChat }) {
  const { t } = useLanguage();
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
      {result.items.map((item, idx) => {
        const style = getCategoryStyle(item.category);
        return (
          <article
            key={`${item.item_name}-${idx}`}
            style={{ animationDelay: `${idx * 70}ms` }}
            className={`eco-card animate-fade-up overflow-hidden ring-1 ${style.ring}`}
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
