import { AlertCircle, KeyRound, RefreshCw } from "lucide-react";

export function ErrorBanner({ error, onRetry }) {
  if (!error) return null;
  const isMissingKey = error.code === "GROQ_KEY_MISSING";
  const isRateLimit = error.code === "GROQ_RATE_LIMIT" || error.status === 429;

  return (
    <div
      role="alert"
      className={`eco-card animate-fade-up flex flex-col gap-3 border p-4 sm:flex-row sm:items-center sm:justify-between ${
        isMissingKey
          ? "border-amber-200 bg-amber-50/90 text-amber-950"
          : "border-rose-200 bg-rose-50/90 text-rose-950"
      }`}
    >
      <div className="flex items-start gap-3">
        {isMissingKey ? (
          <KeyRound className="mt-0.5 h-5 w-5 shrink-0 text-amber-600" />
        ) : (
          <AlertCircle className="mt-0.5 h-5 w-5 shrink-0 text-rose-600" />
        )}
        <div>
          <p className="text-sm font-bold">
            {isMissingKey
              ? "Live AI key not configured"
              : isRateLimit
              ? "Rate limit reached — pause a moment"
              : "Something went wrong"}
          </p>
          <p className="mt-0.5 text-xs leading-relaxed opacity-85">{error.message}</p>
        </div>
      </div>
      {onRetry && !isMissingKey && (
        <button onClick={onRetry} className="eco-btn-ghost shrink-0 text-xs">
          <RefreshCw className="h-3.5 w-3.5" /> Try again
        </button>
      )}
    </div>
  );
}
