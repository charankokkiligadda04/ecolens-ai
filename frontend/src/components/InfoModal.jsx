import { CheckCircle2, Sparkles, X, XCircle } from "lucide-react";

export function InfoModal({ open, onClose, accent = "#059669", headerImage, title, subtitle, examples, doTips, avoid, stat, actionLabel, onAction }) {
  if (!open) return null;

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label={title}
      onClick={onClose}
      className="fixed inset-0 z-[60] flex items-center justify-center bg-slate-950/40 p-4 backdrop-blur-sm"
    >
      <div
        onClick={(e) => e.stopPropagation()}
        className="eco-card relative max-h-[88vh] w-full max-w-xl animate-fade-up overflow-y-auto bg-white/95 shadow-2xl"
      >
        <div className="h-1.5 w-full" style={{ backgroundColor: accent }} />

        <button
          onClick={onClose}
          aria-label="Close"
          className="absolute right-4 top-4 z-10 rounded-full bg-white/90 p-2 text-slate-600 shadow-sm transition hover:bg-slate-100 hover:text-slate-900"
        >
          <X className="h-4 w-4" />
        </button>

        {headerImage && (
          <div className="relative h-48 w-full overflow-hidden bg-[#eef6f2]">
            <img src={headerImage} alt={title} className="h-full w-full object-cover object-center" />
            <div className="pointer-events-none absolute inset-x-0 bottom-0 h-14 bg-gradient-to-t from-white to-transparent" />
          </div>
        )}

        <div className="space-y-4 p-6">
          <div>
            <h2 className="pr-8 text-2xl font-extrabold tracking-tight text-slate-900">{title}</h2>
            <p className="mt-1 text-sm text-slate-600">{subtitle}</p>
          </div>

          {examples?.length > 0 && (
            <div className="flex flex-wrap gap-1.5">
              {examples.map((ex, i) => (
                <span
                  key={i}
                  className="rounded-full border border-slate-200 bg-slate-50 px-3 py-1 text-xs font-semibold text-slate-700"
                >
                  {ex}
                </span>
              ))}
            </div>
          )}

          {doTips?.length > 0 && (
            <div className="rounded-2xl border border-emerald-200/80 bg-emerald-50/55 p-4">
              <ul className="space-y-2 text-sm text-slate-700">
                {doTips.map((tip, i) => (
                  <li key={i} className="flex items-start gap-2">
                    <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600" />
                    <span>{tip}</span>
                  </li>
                ))}
              </ul>
            </div>
          )}

          {avoid?.length > 0 && (
            <div className="rounded-2xl border border-rose-200/80 bg-rose-50/55 p-4">
              <ul className="space-y-2 text-sm text-rose-950">
                {avoid.map((tip, i) => (
                  <li key={i} className="flex items-start gap-2">
                    <XCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-600" />
                    <span>{tip}</span>
                  </li>
                ))}
              </ul>
            </div>
          )}

          {stat && (
            <div className="flex items-start gap-2.5 rounded-2xl bg-slate-900 px-4 py-3 text-xs font-semibold text-white">
              <Sparkles className="mt-0.5 h-4 w-4 shrink-0 text-emerald-300" />
              <span>{stat}</span>
            </div>
          )}

          {actionLabel && onAction && (
            <button onClick={onAction} className="eco-btn-primary w-full">
              {actionLabel}
            </button>
          )}
        </div>
      </div>
    </div>
  );
}
