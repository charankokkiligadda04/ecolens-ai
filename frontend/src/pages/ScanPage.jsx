import { useRef, useState } from "react";
import {
  Camera,
  Loader2,
  Search,
  Sparkles,
  UploadCloud,
  X,
} from "lucide-react";
import { api } from "../api/client";
import { ErrorBanner } from "../components/ErrorBanner";
import { ResultCard } from "../components/ResultCard";
import { useLanguage } from "../context/LanguageContext";
import { CATEGORY_STYLES, compressImageFile } from "../utils/imageAndMeta";

const QUICK_EXAMPLES = [
  "Greasy pizza box",
  "Old phone battery",
  "Clean plastic milk pouch",
  "Broken CFL bulb",
  "Vegetable & fruit peels",
];

export function ScanPage({ onAskChat, lastResult, onResultChange }) {
  const { language, t } = useLanguage();
  const [selectedFile, setSelectedFile] = useState(null);
  const [previewUrl, setPreviewUrl] = useState(null);
  const [textInput, setTextInput] = useState("");
  const [dragging, setDragging] = useState(false);
  const [loading, setLoading] = useState(false);
  const [slowNote, setSlowNote] = useState(false);
  const [error, setError] = useState(null);
  const fileInputRef = useRef(null);
  const slowTimerRef = useRef(null);

  const handlePickFile = (file) => {
    if (!file) return;
    if (!file.type.startsWith("image/")) {
      setError({ message: "Please select a JPG, PNG, or WebP image file." });
      return;
    }
    setError(null);
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    setSelectedFile(file);
    setPreviewUrl(URL.createObjectURL(file));
    onResultChange(null);
  };

  const clearImage = () => {
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    setSelectedFile(null);
    setPreviewUrl(null);
    if (fileInputRef.current) fileInputRef.current.value = "";
  };

  const startTimer = () => {
    setSlowNote(false);
    slowTimerRef.current = setTimeout(() => setSlowNote(true), 6000);
  };

  const stopTimer = () => {
    if (slowTimerRef.current) clearTimeout(slowTimerRef.current);
    setSlowNote(false);
  };

  const runImageClassify = async () => {
    if (!selectedFile || loading) return;
    setError(null);
    setLoading(true);
    startTimer();
    try {
      const optimized = await compressImageFile(selectedFile, 1024, 0.84);
      const res = await api.classifyImage({ file: optimized, language });
      onResultChange(res);
    } catch (err) {
      setError(err);
    } finally {
      stopTimer();
      setLoading(false);
    }
  };

  const runTextClassify = async (overrideText) => {
    const query = (overrideText ?? textInput).trim();
    if (!query || loading) return;
    if (overrideText) setTextInput(overrideText);
    setError(null);
    setLoading(true);
    startTimer();
    try {
      const res = await api.classifyText({ text: query, language });
      onResultChange(res);
    } catch (err) {
      setError(err);
    } finally {
      stopTimer();
      setLoading(false);
    }
  };

  return (
    <div className="space-y-8">
      {/* Clean Hero Header */}
      <section className="mx-auto max-w-3xl text-center">
        <span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-200 bg-emerald-50/90 px-3.5 py-1 text-xs font-semibold text-emerald-800 shadow-sm">
          <Sparkles className="h-3.5 w-3.5 text-emerald-600" />
          {t.heroBadge}
        </span>
        <h1 className="mt-4 text-3xl font-extrabold tracking-tight text-emerald-950 sm:text-5xl sm:leading-[1.12]">
          {t.heroTitle}
        </h1>
        <p className="mx-auto mt-3 max-w-2xl text-sm leading-relaxed text-slate-600 sm:text-base">
          {t.heroSub}
        </p>
      </section>

      {/* Main Scan Studio Card */}
      <section className="eco-card mx-auto max-w-3xl p-4 sm:p-6">
        {/* Dropzone / Preview */}
        {!previewUrl ? (
          <div
            onDragOver={(e) => {
              e.preventDefault();
              setDragging(true);
            }}
            onDragLeave={() => setDragging(false)}
            onDrop={(e) => {
              e.preventDefault();
              setDragging(false);
              handlePickFile(e.dataTransfer.files?.[0]);
            }}
            onClick={() => fileInputRef.current?.click()}
            role="button"
            tabIndex={0}
            onKeyDown={(e) => e.key === "Enter" && fileInputRef.current?.click()}
            className={`group flex cursor-pointer flex-col items-center justify-center rounded-2xl border-2 border-dashed px-6 py-12 text-center transition-all duration-200 ${
              dragging
                ? "border-emerald-500 bg-emerald-50/80 shadow-glow"
                : "border-emerald-900/15 bg-gradient-to-b from-emerald-50/40 to-white hover:border-emerald-400 hover:bg-emerald-50/50"
            }`}
          >
            <div className="mb-3 flex h-14 w-14 items-center justify-center rounded-2xl bg-gradient-to-br from-emerald-500 to-emerald-700 text-white shadow-lg shadow-emerald-900/15 transition group-hover:scale-105">
              <UploadCloud className="h-7 w-7" />
            </div>
            <p className="text-base font-bold text-slate-900">{t.dropTitle}</p>
            <p className="mt-1 text-xs text-slate-500">{t.dropSub}</p>
            <div className="mt-4 inline-flex items-center gap-1.5 rounded-full border border-emerald-200 bg-white px-3.5 py-1.5 text-xs font-semibold text-emerald-800 shadow-sm">
              <Camera className="h-3.5 w-3.5" />
              Upload / Take Photo
            </div>
            <input
              ref={fileInputRef}
              type="file"
              accept="image/jpeg,image/png,image/webp"
              capture="environment"
              onChange={(e) => handlePickFile(e.target.files?.[0])}
              className="hidden"
            />
          </div>
        ) : (
          <div className="space-y-4">
            <div className="relative overflow-hidden rounded-2xl border border-emerald-950/10 bg-slate-950/5">
              <img
                src={previewUrl}
                alt="Waste preview"
                className="mx-auto max-h-80 w-full object-contain"
              />
              {loading && (
                <div className="pointer-events-none absolute inset-0 bg-emerald-950/15">
                  <div className="absolute left-0 right-0 h-1 animate-scan-beam bg-gradient-to-r from-transparent via-emerald-400 to-transparent shadow-[0_0_20px_rgba(16,185,129,0.9)]" />
                </div>
              )}
              {!loading && (
                <button
                  onClick={clearImage}
                  aria-label="Remove photo"
                  className="absolute right-3 top-3 flex h-8 w-8 items-center justify-center rounded-full bg-slate-900/70 text-white backdrop-blur transition hover:bg-rose-600"
                >
                  <X className="h-4 w-4" />
                </button>
              )}
            </div>

            <div className="flex flex-wrap items-center justify-between gap-3">
              <span className="truncate text-xs font-medium text-slate-500">
                {selectedFile?.name}
              </span>
              <button
                onClick={runImageClassify}
                disabled={loading}
                className="eco-btn-primary w-full sm:w-auto"
              >
                {loading ? (
                  <>
                    <Loader2 className="h-4 w-4 animate-spin" />
                    Analyzing pixels...
                  </>
                ) : (
                  <>
                    <Sparkles className="h-4 w-4" />
                    {t.analyzeBtn}
                  </>
                )}
              </button>
            </div>
          </div>
        )}

        {/* Divider */}
        <div className="my-5 flex items-center gap-3 text-[11px] font-semibold uppercase tracking-widest text-slate-400">
          <span className="h-px flex-1 bg-slate-200/80" />
          or describe by text
          <span className="h-px flex-1 bg-slate-200/80" />
        </div>

        {/* Text Classification Bar */}
        <form
          onSubmit={(e) => {
            e.preventDefault();
            runTextClassify();
          }}
          className="flex flex-col gap-2 sm:flex-row"
        >
          <div className="relative flex-1">
            <Search className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
            <input
              value={textInput}
              onChange={(e) => setTextInput(e.target.value)}
              placeholder={t.textPlaceholder}
              className="eco-input pl-10"
            />
          </div>
          <button
            type="submit"
            disabled={loading || !textInput.trim()}
            className="eco-btn-primary shrink-0"
          >
            {loading && !selectedFile ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : (
              "Check Bin"
            )}
          </button>
        </form>

        {/* Quick Example Chips */}
        <div className="mt-3 flex flex-wrap gap-1.5">
          {QUICK_EXAMPLES.map((ex) => (
            <button
              key={ex}
              type="button"
              onClick={() => runTextClassify(ex)}
              disabled={loading}
              className="rounded-full border border-slate-200/80 bg-white px-3 py-1 text-[11px] font-medium text-slate-600 transition hover:border-emerald-300 hover:bg-emerald-50 hover:text-emerald-900 disabled:opacity-50"
            >
              {ex}
            </button>
          ))}
        </div>

        {slowNote && (
          <p className="mt-3 text-center text-xs font-medium text-emerald-700">
            AI server is waking up or inspecting a detailed photo — hang tight...
          </p>
        )}
      </section>

      {/* Error & Live Result */}
      <div className="mx-auto max-w-3xl space-y-5">
        <ErrorBanner
          error={error}
          onRetry={selectedFile ? runImageClassify : () => runTextClassify()}
        />
        <ResultCard result={lastResult} onAskChat={onAskChat} />
      </div>

      {/* Minimal 5-Bin Reference Strip */}
      <section className="mx-auto max-w-4xl pt-2">
        <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-5">
          {Object.entries(CATEGORY_STYLES).map(([key, st]) => (
            <div
              key={key}
              className={`rounded-2xl border ${st.border} ${st.bg} px-3 py-2.5 text-center`}
            >
              <span
                className="mx-auto mb-1.5 block h-2.5 w-2.5 rounded-full"
                style={{ backgroundColor: st.color }}
              />
              <p className={`text-xs font-bold ${st.text}`}>{st.label}</p>
              <p className="text-[10px] text-slate-500">{st.short}</p>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
