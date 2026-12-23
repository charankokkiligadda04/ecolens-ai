import {
  AlertTriangle,
  BookOpen,
  CheckCircle2,
  MessageCircle,
  Sparkles,
  Sprout,
} from "lucide-react";
import { CategoryBadge } from "./CategoryBadge";
import { getCategoryStyle } from "../utils/imageAndMeta";
import { useLanguage } from "../context/LanguageContext";

export function ResultCard({ result, onAskChat }) {
  const { t } = useLanguage();
  if (!result) return null;

  if (result.needs_retake) {
    return (
      <div className="eco-card animate-fade-up border border-amber-200 bg-amber-50/85 p-6 text-center">
        <AlertTriangle className="mx-auto mb-3 h-10 w-10 text-amber-500" />
        <h3 className="text-lg font-bold text-amber-950">Need a clearer photo</h3>
        <p className="mx-auto mt-1 max-w-md text-sm text-amber-900/80">
          {result.retake_message ||
            "Please take a closer, well-lit photo so I can identify the waste item accurately."}
        </p>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      {result.items.map((item, idx) => {
        const style = getCategoryStyle(item.category);
        const pct = Math.round((item.confidence || 0.75) * 100);
        return (
          <article
            key={`${item.item_name}-${idx}`}
            className={`eco-card animate-fade-up overflow-hidden border ${style.border}`}
          >
            {/* Top colored accent bar */}
            <div className={`h-1.5 w-full ${style.bar}`} />

            <div className="p-5 sm:p-6">
              {/* Header */}
              <div className="flex flex-wrap items-start justify-between gap-4">
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <CategoryBadge category={item.category} size="lg" />
                    <span className="eco-pill bg-slate-100 text-slate-600 capitalize">
                      {item.material}
                    </span>
                    {item.is_ewaste && (
                      <span className="eco-pill bg-amber-100 text-amber-900">E-Waste</span>
                    )}
                  </div>
                  <h3 className="mt-3 text-2xl font-extrabold tracking-tight text-slate-900">
                    {item.item_name}
                  </h3>
                  <p className="mt-0.5 text-sm font-medium text-emerald-800">{item.bin_label}</p>
                </div>

                {/* Confidence meter */}
                <div className="min-w-[120px] rounded-2xl border border-slate-100 bg-slate-50/80 px-3.5 py-2.5">
                  <div className="flex items-center justify-between text-xs font-semibold text-slate-500">
                    <span>Confidence</span>
                    <span className="text-slate-900">{pct}%</span>
                  </div>
                  <div className="mt-1.5 h-2 w-full overflow-hidden rounded-full bg-slate-200/80">
                    <div
                      className={`h-full rounded-full transition-all duration-700 ${style.bar}`}
                      style={{ width: `${pct}%` }}
                    />
                  </div>
                </div>
              </div>

              {/* Forced Safety Warning for E-Waste / Hazardous */}
              {item.safety_warning && (
                <div className="mt-4 flex items-start gap-3 rounded-2xl border border-rose-200 bg-rose-50 px-4 py-3 text-rose-950">
                  <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-rose-600" />
                  <div>
                    <p className="text-xs font-bold uppercase tracking-wide text-rose-700">
                      Safety Warning
                    </p>
                    <p className="mt-0.5 text-sm leading-relaxed">{item.safety_warning}</p>
                  </div>
                </div>
              )}

              {/* Contamination Note */}
              {item.contamination_note && (
                <div className="mt-3 rounded-2xl border border-amber-200/80 bg-amber-50/70 px-4 py-2.5 text-xs font-medium text-amber-900">
                  <span className="font-bold">Condition note:</span> {item.contamination_note}
                </div>
              )}

              {/* Explanation */}
              <p className="mt-4 text-sm leading-relaxed text-slate-700">{item.explanation}</p>

              {/* Steps & Reuse columns */}
              <div className="mt-5 grid gap-4 md:grid-cols-2">
                <div className="rounded-2xl border border-slate-100 bg-slate-50/70 p-4">
                  <h4 className="mb-2.5 flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-slate-600">
                    <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                    How to Dispose Safely
                  </h4>
                  <ol className="space-y-2 text-sm text-slate-700">
                    {(item.disposal_steps || []).map((step, i) => (
                      <li key={i} className="flex gap-2.5">
                        <span className="mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-emerald-600/10 text-[11px] font-bold text-emerald-800">
                          {i + 1}
                        </span>
                        <span className="leading-snug">{step}</span>
                      </li>
                    ))}
                  </ol>
                </div>

                <div className="rounded-2xl border border-emerald-100/80 bg-emerald-50/45 p-4">
                  <h4 className="mb-2.5 flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-emerald-900">
                    <Sparkles className="h-4 w-4 text-emerald-600" />
                    Recycle & Reuse Ideas
                  </h4>
                  <ul className="space-y-2 text-sm text-slate-700">
                    {(item.recycling_reuse_tips || []).map((tip, i) => (
                      <li key={i} className="flex gap-2">
                        <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-emerald-500" />
                        <span className="leading-snug">{tip}</span>
                      </li>
                    ))}
                  </ul>
                  {item.waste_reduction_tip && (
                    <div className="mt-3 flex items-start gap-2 rounded-xl bg-white/80 px-3 py-2 text-xs text-emerald-900">
                      <Sprout className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-600" />
                      <span>
                        <strong>Reduce tip:</strong> {item.waste_reduction_tip}
                      </span>
                    </div>
                  )}
                </div>
              </div>

              {/* Footer Actions */}
              {idx === 0 && (
                <div className="mt-5 flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 pt-4">
                  <div className="flex flex-wrap items-center gap-1.5">
                    {(result.rag_sources || []).slice(0, 3).map((src, sIdx) => (
                      <span
                        key={sIdx}
                        title={src.excerpt}
                        className="inline-flex items-center gap-1 rounded-full bg-slate-100 px-2.5 py-1 text-[11px] font-medium text-slate-600"
                      >
                        <BookOpen className="h-3 w-3 text-emerald-600" />
                        {src.section}
                      </span>
                    ))}
                  </div>
                  {onAskChat && (
                    <button
                      onClick={() =>
                        onAskChat({
                          id: result.id,
                          name: item.item_name,
                        })
                      }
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
