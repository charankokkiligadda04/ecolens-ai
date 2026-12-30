import { useRef, useState } from "react";
import {
  AlertTriangle,
  Camera,
  Cpu,
  Leaf,
  Loader2,
  Mic,
  Recycle,
  Search,
  Sparkles,
  Trash2,
  UploadCloud,
  X,
} from "lucide-react";
import { api } from "../api/client";
import { CameraModal } from "../components/CameraModal";
import { ErrorBanner } from "../components/ErrorBanner";
import { InfoModal } from "../components/InfoModal";
import { ResultCard } from "../components/ResultCard";
import { useAuth } from "../context/AuthContext";
import { useLanguage } from "../context/LanguageContext";
import { AWARENESS_DETAILS, BIN_DETAILS } from "../data/cardDetails";
import { CATEGORY_STYLES, compressImageFile } from "../utils/imageAndMeta";

const BIN_ICONS = {
  biodegradable: Leaf,
  recyclable: Recycle,
  hazardous: AlertTriangle,
  electronic: Cpu,
  residual: Trash2,
};

export function ScanPage({ onAskChat, onNavigate, lastResult, onResultChange }) {
  const { language, t } = useLanguage();
  const { requireAuth } = useAuth();
  const [modalInfo, setModalInfo] = useState(null);
  const quickExamples = [
    { text: t.ex1, color: "#10B981" },
    { text: t.ex2, color: "#F59E0B" },
    { text: t.ex3, color: "#0EA5E9" },
    { text: t.ex4, color: "#F43F5E" },
    { text: t.ex5, color: "#10B981" },
  ];
  const [selectedFile, setSelectedFile] = useState(null);
  const [previewUrl, setPreviewUrl] = useState(null);
  const [textInput, setTextInput] = useState("");
  const [dragging, setDragging] = useState(false);
  const [loading, setLoading] = useState(false);
  const [slowNote, setSlowNote] = useState(false);
  const [error, setError] = useState(null);
  const [cameraOpen, setCameraOpen] = useState(false);
  const fileInputRef = useRef(null);
  const cameraInputRef = useRef(null);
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
    if (cameraInputRef.current) cameraInputRef.current.value = "";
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
    if (!requireAuth(t.authReasonScan)) return;
    setError(null);
    setLoading(true);
    startTimer();
    try {
      const optimized = await compressImageFile(selectedFile, 1280, 0.88);
      const res = await api.classifyImage({ file: optimized, language });
      onResultChange(res);
    } catch (err) {
      if (err.code === "AUTH_REQUIRED") {
        requireAuth(t.authReasonScan);
      } else {
        setError(err);
      }
    } finally {
      stopTimer();
      setLoading(false);
    }
  };

  const runTextClassify = async (overrideText) => {
    const query = (overrideText ?? textInput).trim();
    if (!query || loading) return;
    if (!requireAuth(t.authReasonScan)) return;
    if (overrideText) setTextInput(overrideText);
    setError(null);
    setLoading(true);
    startTimer();
    try {
      const res = await api.classifyText({ text: query, language });
      onResultChange(res);
    } catch (err) {
      if (err.code === "AUTH_REQUIRED") {
        requireAuth(t.authReasonScan);
      } else {
        setError(err);
      }
    } finally {
      stopTimer();
      setLoading(false);
    }
  };

  const openBinCard = (key) => {
    const base = BIN_DETAILS[key];
    if (!base) return;
    const loc = base[language] || base.en;
    setModalInfo({
      accent: base.color,
      title: loc.title,
      subtitle: loc.subtitle,
      examples: loc.examples,
      doTips: loc.doTips,
      avoid: loc.avoid,
      actionLabel: loc.action,
      targetTab: base.targetTab,
      targetSub: base.targetSub,
    });
  };

  const openAwarenessCard = (id) => {
    const base = AWARENESS_DETAILS[id];
    if (!base) return;
    const loc = base[language] || base.en;
    setModalInfo({
      accent: base.color,
      headerImage: base.img,
      title: loc.title,
      subtitle: loc.subtitle,
      doTips: loc.points,
      stat: loc.stat,
      actionLabel: loc.action,
      targetTab: base.targetTab,
      targetSub: base.targetSub,
    });
  };

  return (
    <div className="space-y-9">
      {/* Editorial Hero Header */}
      <section className="mx-auto max-w-3xl pt-4 text-center animate-fade-up">
        <span className="tech-chip !rounded-full !px-4 !py-1.5 !text-xs !normal-case !tracking-normal border-emerald-200/90 bg-white/85 !text-emerald-800 shadow-sm backdrop-blur">
          <Sparkles className="h-3.5 w-3.5 text-emerald-500" />
          {t.heroBadge}
        </span>
        <h1 className="eco-gradient-text mt-5 text-[1.8rem] font-extrabold leading-[1.18] tracking-tight sm:text-4xl lg:text-5xl lg:leading-[1.13]">
          {t.heroTitle}
        </h1>
        <p className="mx-auto mt-3.5 max-w-2xl text-sm leading-relaxed text-slate-600 sm:text-base">
          {t.heroSub}
        </p>

        {/* Compact Capability Trust Strip */}
        <div className="mt-5 flex flex-wrap items-center justify-center gap-2 text-[11px] font-semibold text-emerald-900/80">
          <span className="inline-flex items-center gap-1.5 rounded-full bg-white/75 px-3 py-1 ring-1 ring-emerald-950/[0.06]">
            <Camera className="h-3 w-3 text-emerald-600" /> {t.trustVision}
          </span>
          <span className="inline-flex items-center gap-1.5 rounded-full bg-white/75 px-3 py-1 ring-1 ring-emerald-950/[0.06]">
            <Recycle className="h-3 w-3 text-sky-600" /> {t.trustRag}
          </span>
          <span className="inline-flex items-center gap-1.5 rounded-full bg-white/75 px-3 py-1 ring-1 ring-emerald-950/[0.06]">
            <Mic className="h-3 w-3 text-amber-600" /> {t.trustVoice}
          </span>
        </div>
      </section>

      {/* Elevated Main Scan Studio Card */}
      <section className="eco-card tech-frame relative mx-auto max-w-3xl overflow-hidden p-4 sm:p-7">
        {/* Soft corner glow accent */}
        <div className="pointer-events-none absolute -right-16 -top-16 h-48 w-48 rounded-full bg-emerald-400/15 blur-3xl" />
        <div className="pointer-events-none absolute -bottom-16 -left-16 h-48 w-48 rounded-full bg-teal-400/15 blur-3xl" />

        <div className="relative">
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
              className={`group flex cursor-pointer flex-col items-center justify-center rounded-3xl border-2 border-dashed px-6 py-12 text-center transition-all duration-300 sm:py-14 ${
                dragging
                  ? "border-emerald-500 bg-emerald-50/90 shadow-glow"
                  : "border-emerald-900/15 bg-gradient-to-b from-emerald-50/50 via-white/80 to-teal-50/30 hover:border-emerald-400 hover:shadow-glow"
              }`}
            >
              <div className="relative mb-4 animate-float-slow">
                <div className="absolute inset-0 rounded-3xl bg-emerald-400/35 blur-xl transition group-hover:bg-emerald-400/55" />
                <div className="relative flex h-16 w-16 items-center justify-center rounded-3xl bg-gradient-to-br from-emerald-400 via-emerald-600 to-teal-800 text-white shadow-xl shadow-emerald-900/25 ring-2 ring-white/80 transition-transform duration-300 group-hover:scale-105">
                  <UploadCloud className="h-8 w-8" />
                </div>
              </div>
              <p className="text-lg font-extrabold tracking-tight text-emerald-950">
                {t.dropTitle}
              </p>
              <p className="mt-1 text-xs text-slate-500 sm:text-sm">{t.dropSub}</p>
              <div className="mt-5 flex flex-wrap items-center justify-center gap-2.5">
                <button
                  type="button"
                  onClick={(e) => {
                    e.stopPropagation();
                    fileInputRef.current?.click();
                  }}
                  className="inline-flex items-center gap-2 rounded-full bg-gradient-to-r from-emerald-600 to-teal-700 px-5 py-2.5 text-xs font-bold text-white shadow-md shadow-emerald-900/20 transition hover:scale-105 active:scale-95"
                >
                  <UploadCloud className="h-3.5 w-3.5" />
                  {t.uploadBtn}
                </button>
                <button
                  type="button"
                  onClick={(e) => {
                    e.stopPropagation();
                    setCameraOpen(true);
                  }}
                  className="inline-flex items-center gap-2 rounded-full border border-emerald-300 bg-white/95 px-5 py-2.5 text-xs font-bold text-emerald-900 shadow-sm transition hover:scale-105 hover:bg-emerald-50 active:scale-95"
                >
                  <Camera className="h-3.5 w-3.5 text-emerald-600" />
                  {t.takePhotoBtn}
                </button>
              </div>
              {/* Gallery / File Upload picker (NO capture attribute so phones open Gallery/Files!) */}
              <input
                ref={fileInputRef}
                type="file"
                accept="image/jpeg,image/png,image/webp,image/avif"
                onChange={(e) => handlePickFile(e.target.files?.[0])}
                className="hidden"
              />
              {/* Direct Rear Camera capture for mobile devices */}
              <input
                ref={cameraInputRef}
                type="file"
                accept="image/*"
                capture="environment"
                onChange={(e) => handlePickFile(e.target.files?.[0])}
                className="hidden"
              />
            </div>
          ) : (
            <div className="space-y-4">
              <div className="relative overflow-hidden rounded-3xl border border-emerald-950/10 bg-gradient-to-b from-slate-100/80 to-white shadow-inner">
                <img
                  src={previewUrl}
                  alt="Waste preview"
                  className="mx-auto max-h-80 w-full object-contain p-2"
                />
                {loading && (
                  <div className="pointer-events-none absolute inset-0 bg-emerald-950/15 backdrop-blur-[1px]">
                    <div className="absolute left-0 right-0 h-1.5 animate-scan-beam bg-gradient-to-r from-transparent via-emerald-400 to-transparent shadow-[0_0_24px_rgba(16,185,129,1)]" />
                    <div className="absolute bottom-3 left-1/2 -translate-x-1/2 rounded-full bg-emerald-950/80 px-4 py-1.5 text-xs font-semibold text-emerald-100 shadow-lg">
                      {t.analyzingOverlay}
                    </div>
                  </div>
                )}
                {!loading && (
                  <button
                    onClick={clearImage}
                    aria-label="Remove photo"
                    className="absolute right-3 top-3 flex h-9 w-9 items-center justify-center rounded-full bg-slate-900/75 text-white shadow-md backdrop-blur transition hover:scale-105 hover:bg-rose-600"
                  >
                    <X className="h-4 w-4" />
                  </button>
                )}
              </div>

              <div className="flex flex-wrap items-center justify-between gap-3">
                <span className="truncate rounded-full bg-slate-100 px-3 py-1 text-xs font-semibold text-slate-600">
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
                      {t.analyzingPixels}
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
          <div className="my-6 flex items-center gap-3 text-[11px] font-bold uppercase tracking-[0.18em] text-slate-400">
            <span className="h-px flex-1 bg-gradient-to-r from-transparent to-emerald-900/15" />
            {t.orText}
            <span className="h-px flex-1 bg-gradient-to-l from-transparent to-emerald-900/15" />
          </div>

          {/* Text Classification Bar */}
          <form
            onSubmit={(e) => {
              e.preventDefault();
              runTextClassify();
            }}
            className="flex flex-col gap-2.5 sm:flex-row"
          >
            <div className="relative flex-1">
              <Search className="pointer-events-none absolute left-4 top-1/2 h-4 w-4 -translate-y-1/2 text-emerald-600/70" />
              <input
                value={textInput}
                onChange={(e) => setTextInput(e.target.value)}
                placeholder={t.textPlaceholder}
                className="eco-input pl-11"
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
                t.checkBin
              )}
            </button>
          </form>

          {/* Colored-Dot Quick Example Chips */}
          <div className="mt-3.5 flex flex-wrap justify-center gap-2 sm:justify-start">
            {quickExamples.map((ex) => (
              <button
                key={ex.text}
                type="button"
                onClick={() => runTextClassify(ex.text)}
                disabled={loading}
                className="inline-flex items-center gap-1.5 rounded-full border border-slate-200/80 bg-white/95 px-3 py-1.5 text-[11px] font-semibold text-slate-600 shadow-sm transition hover:-translate-y-0.5 hover:border-emerald-300 hover:bg-emerald-50 hover:text-emerald-950 disabled:opacity-50"
              >
                <span
                  className="h-2 w-2 rounded-full"
                  style={{ backgroundColor: ex.color }}
                />
                {ex.text}
              </button>
            ))}
          </div>

          {slowNote && (
            <p className="mt-3 text-center text-xs font-semibold text-emerald-700">
              {t.slowNote}
            </p>
          )}
        </div>
      </section>

      {/* Error & Live Result */}
      <div className="mx-auto max-w-5xl space-y-5">
        <ErrorBanner
          error={error}
          onRetry={selectedFile ? runImageClassify : () => runTextClassify()}
        />
        <ResultCard result={lastResult} previewUrl={previewUrl} onAskChat={onAskChat} />
      </div>

      {/* Rich 5-Bin Bento Strip + Animated Awareness Story Cards */}
      <section className="mx-auto max-w-5xl space-y-6">
        <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-3 md:grid-cols-5 sm:gap-3">
          {Object.entries(CATEGORY_STYLES).map(([key, st], idx) => {
            const Icon = BIN_ICONS[key] || Trash2;
            return (
              <button
                key={key}
                type="button"
                onClick={() => openBinCard(key)}
                style={{ animationDelay: `${idx * 55}ms` }}
                className={`group animate-fade-up relative overflow-hidden rounded-3xl border ${st.border} bg-white/90 p-3 text-center shadow-[0_8px_24px_-12px_rgba(6,78,59,0.14)] backdrop-blur-md transition-all duration-300 hover:-translate-y-1.5 hover:bg-white hover:shadow-[0_18px_36px_-14px_rgba(6,78,59,0.22)] focus:outline-none focus:ring-2 focus:ring-emerald-400/50 sm:p-3.5 ${
                  idx === 4 ? "col-span-2 sm:col-span-1" : ""
                }`}
              >
                <span
                  className="pointer-events-none absolute inset-x-0 top-0 h-1 opacity-75 transition-opacity group-hover:opacity-100"
                  style={{ backgroundColor: st.color }}
                />
                <span
                  className={`mx-auto mb-2 mt-0.5 flex h-11 w-11 items-center justify-center rounded-2xl ${st.bg} ${st.text} shadow-sm ring-1 ring-white transition-transform duration-300 group-hover:scale-110`}
                >
                  <Icon className="h-5 w-5" />
                </span>
                <p className={`text-xs font-extrabold ${st.text}`}>{t[`cat_${key}`] || st.label}</p>
                <p className="mt-0.5 text-[10px] font-medium text-slate-500">
                  {t[`cat_${key}_short`] || st.short}
                </p>
                <span className="mt-1.5 block text-[9px] font-bold text-emerald-700/60 transition group-hover:text-emerald-700">
                  {t.tapExplore} →
                </span>
              </button>
            );
          })}
        </div>

        {/* Why Segregation Matters — 3 Animated Awareness Cards */}
        <div className="space-y-3">
          <div className="text-center">
            <p className="text-[11px] font-extrabold uppercase tracking-[0.2em] text-emerald-800/75">
              {t.whyMatters}
            </p>
          </div>
          <div className="grid gap-4 md:grid-cols-3">
            {[
              {
                id: "recycle_smart",
                img: "/images/eco-bins-banner.jpg",
                badge: t.card1Badge,
                title: t.card1Title,
                desc: t.card1Desc,
                badgeClass: "bg-emerald-600 text-white",
              },
              {
                id: "reuse_upcycle",
                img: "/images/awareness-reuse.jpg",
                badge: t.card2Badge,
                title: t.card2Title,
                desc: t.card2Desc,
                badgeClass: "bg-teal-600 text-white",
              },
              {
                id: "community_recycle",
                img: "/images/community-sorting.jpg",
                badge: t.card3Badge,
                title: t.card3Title,
                desc: t.card3Desc,
                badgeClass: "bg-sky-600 text-white",
              },
            ].map((card, i) => (
              <button
                key={card.id}
                type="button"
                onClick={() => openAwarenessCard(card.id)}
                style={{ animationDelay: `${i * 90}ms` }}
                className="eco-card-hover group animate-fade-up overflow-hidden p-2 text-left focus:outline-none focus:ring-2 focus:ring-emerald-400/50"
              >
                <div className="relative h-44 overflow-hidden rounded-[1.35rem] bg-[#eef6f2]">
                  <img
                    src={card.img}
                    alt={card.title}
                    className="h-full w-full object-cover object-center transition-transform duration-700 group-hover:scale-105"
                  />
                  <div className="pointer-events-none absolute inset-x-0 bottom-0 h-14 bg-gradient-to-t from-slate-950/35 to-transparent" />
                  <span
                    className={`absolute left-3 top-3 rounded-full px-3 py-1 text-[10px] font-bold shadow-md ring-1 ring-white/30 ${card.badgeClass}`}
                  >
                    {card.badge}
                  </span>
                </div>
                <div className="px-2.5 pb-2.5 pt-3">
                  <h3 className="text-sm font-extrabold text-slate-900 group-hover:text-emerald-800">
                    {card.title}
                  </h3>
                  <p className="mt-1 text-xs leading-relaxed text-slate-600">{card.desc}</p>
                  <span className="mt-2 inline-block text-[11px] font-bold text-emerald-700">
                    {t.tapExplore} →
                  </span>
                </div>
              </button>
            ))}
          </div>
        </div>
      </section>

      <InfoModal
        open={Boolean(modalInfo)}
        onClose={() => setModalInfo(null)}
        accent={modalInfo?.accent}
        headerImage={modalInfo?.headerImage}
        title={modalInfo?.title}
        subtitle={modalInfo?.subtitle}
        examples={modalInfo?.examples}
        doTips={modalInfo?.doTips}
        avoid={modalInfo?.avoid}
        stat={modalInfo?.stat}
        actionLabel={modalInfo?.actionLabel}
        onAction={() => {
          const tab = modalInfo?.targetTab;
          const sub = modalInfo?.targetSub;
          setModalInfo(null);
          if (tab && onNavigate) onNavigate(tab, sub);
        }}
      />

      <CameraModal
        open={cameraOpen}
        onClose={() => setCameraOpen(false)}
        onCapture={handlePickFile}
        onFallback={() => cameraInputRef.current?.click()}
        title={t.takePhotoBtn}
      />
    </div>
  );
}
