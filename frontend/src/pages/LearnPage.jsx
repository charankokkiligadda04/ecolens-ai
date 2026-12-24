import { useEffect, useRef, useState } from "react";
import { toPng } from "html-to-image";
import {
  AlertTriangle,
  Award,
  CheckCircle2,
  Download,
  GraduationCap,
  Leaf,
  Loader2,
  Palette,
  Sparkles,
  XCircle,
} from "lucide-react";
import { api } from "../api/client";
import { ErrorBanner } from "../components/ErrorBanner";
import { useAuth } from "../context/AuthContext";
import { useLanguage } from "../context/LanguageContext";

const POSTER_THEMES = {
  emerald: "from-emerald-800 via-emerald-700 to-teal-600",
  ocean: "from-sky-800 via-sky-700 to-cyan-600",
  amber: "from-amber-700 via-orange-600 to-amber-500",
  coral: "from-rose-800 via-rose-600 to-orange-500",
};

export function LearnPage({ initialSub = "poster" }) {
  const { language, t } = useLanguage();
  const [sub, setSub] = useState(initialSub);

  useEffect(() => {
    if (initialSub) setSub(initialSub);
  }, [initialSub]);

  return (
    <div className="space-y-6">
      <div className="text-center">
        <h1 className="text-2xl font-extrabold tracking-tight text-emerald-950 sm:text-3xl">
          {t.learnTitle}
        </h1>
        <p className="mt-1 text-sm text-slate-600">{t.learnSub}</p>
      </div>

      <div className="flex justify-center gap-2">
        <button
          onClick={() => setSub("poster")}
          className={`inline-flex items-center gap-2 rounded-full px-5 py-2 text-sm font-semibold transition ${
            sub === "poster"
              ? "bg-emerald-800 text-white shadow-md"
              : "border border-emerald-950/10 bg-white text-slate-600 hover:border-emerald-300"
          }`}
        >
          <Palette className="h-4 w-4" /> {t.subPoster}
        </button>
        <button
          onClick={() => setSub("quiz")}
          className={`inline-flex items-center gap-2 rounded-full px-5 py-2 text-sm font-semibold transition ${
            sub === "quiz"
              ? "bg-emerald-800 text-white shadow-md"
              : "border border-emerald-950/10 bg-white text-slate-600 hover:border-emerald-300"
          }`}
        >
          <GraduationCap className="h-4 w-4" /> {t.subQuiz}
        </button>
      </div>

      {sub === "poster" ? (
        <PosterStudio language={language} t={t} />
      ) : (
        <QuizSection language={language} t={t} />
      )}
    </div>
  );
}

function PosterStudio({ language, t }) {
  const { requireAuth } = useAuth();
  const [topic, setTopic] = useState("");
  const [audience, setAudience] = useState("");
  const [aiPoster, setAiPoster] = useState(null);
  const [offTopicMsg, setOffTopicMsg] = useState("");
  const [themeOverride, setThemeOverride] = useState("emerald");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const posterRef = useRef(null);

  useEffect(() => {
    setAiPoster(null);
    setOffTopicMsg("");
  }, [language]);

  const defaultPoster = {
    headline: t.defPosterHeadline,
    subtitle: t.defPosterSubtitle,
    badge_text: t.defPosterBadge,
    do_list: [t.defPosterDo1, t.defPosterDo2, t.defPosterDo3],
    dont_list: [t.defPosterDont1, t.defPosterDont2, t.defPosterDont3],
    key_stat: t.defPosterStat,
    cta: t.defPosterCta,
    theme: "emerald",
  };
  const poster = aiPoster || defaultPoster;

  const handleGenerate = async (e) => {
    e.preventDefault();
    if (!requireAuth(t.authReasonLearn)) return;
    setLoading(true);
    setError(null);
    setOffTopicMsg("");
    try {
      const res = await api.generatePoster({
        topic: topic.trim() || t.defPosterTopic,
        audience: audience.trim() || t.defPosterAudience,
        language,
      });
      if (res?.off_topic) {
        setOffTopicMsg(res.message || t.offTopicTitle);
        return;
      }
      setAiPoster(res.poster);
      if (res.poster?.theme && POSTER_THEMES[res.poster.theme]) {
        setThemeOverride(res.poster.theme);
      }
    } catch (err) {
      if (err.code === "AUTH_REQUIRED") {
        requireAuth(t.authReasonLearn);
      } else {
        setError(err);
      }
    } finally {
      setLoading(false);
    }
  };

  const downloadPng = async () => {
    if (!posterRef.current) return;
    const dataUrl = await toPng(posterRef.current, { pixelRatio: 2, cacheBust: true });
    const link = document.createElement("a");
    link.download = `ecolens-poster-${Date.now()}.png`;
    link.href = dataUrl;
    link.click();
  };

  const gradient = POSTER_THEMES[themeOverride] || POSTER_THEMES.emerald;

  return (
    <div className="grid gap-6 lg:grid-cols-12">
      {/* Controls */}
      <form onSubmit={handleGenerate} className="eco-card space-y-4 p-5 lg:col-span-5">
        <div>
          <label className="mb-1.5 block text-xs font-bold uppercase tracking-wide text-slate-500">
            {t.posterTopic}
          </label>
          <input
            value={topic}
            onChange={(e) => setTopic(e.target.value)}
            placeholder={t.defPosterTopic}
            className="eco-input"
          />
        </div>
        <div>
          <label className="mb-1.5 block text-xs font-bold uppercase tracking-wide text-slate-500">
            {t.audience}
          </label>
          <input
            value={audience}
            onChange={(e) => setAudience(e.target.value)}
            placeholder={t.defPosterAudience}
            className="eco-input"
          />
        </div>
        <div>
          <label className="mb-1.5 block text-xs font-bold uppercase tracking-wide text-slate-500">
            {t.colorTheme}
          </label>
          <div className="flex flex-wrap gap-2">
            {Object.keys(POSTER_THEMES).map((th) => (
              <button
                key={th}
                type="button"
                onClick={() => setThemeOverride(th)}
                className={`rounded-full px-3 py-1.5 text-xs font-semibold capitalize transition ${
                  themeOverride === th
                    ? "bg-slate-900 text-white"
                    : "border border-slate-200 bg-white text-slate-600"
                }`}
              >
                {t[`theme_${th}`] || th}
              </button>
            ))}
          </div>
        </div>
        <ErrorBanner error={error} />
        {offTopicMsg && (
          <div className="flex items-start gap-2.5 rounded-2xl border border-amber-200 bg-amber-50/90 p-3.5 text-xs text-amber-950">
            <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />
            <div>
              <p className="font-bold">{t.offTopicTitle}</p>
              <p className="mt-0.5 text-amber-900">{offTopicMsg}</p>
            </div>
          </div>
        )}
        <div className="flex flex-wrap gap-2 pt-2">
          <button type="submit" disabled={loading} className="eco-btn-primary flex-1">
            {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Sparkles className="h-4 w-4" />}
            {t.genWithAi}
          </button>
          <button type="button" onClick={downloadPng} className="eco-btn-ghost">
            <Download className="h-4 w-4" /> {t.pngBtn}
          </button>
        </div>
        <p className="text-[11px] text-slate-500">{t.posterHint}</p>
      </form>

      {/* Live Crisp Poster Canvas */}
      <div className="lg:col-span-7">
        <div
          ref={posterRef}
          className={`relative overflow-hidden rounded-[2rem] bg-gradient-to-br ${gradient} p-5 text-white shadow-2xl sm:p-8`}
        >
          {/* Decorative soft rings */}
          <div className="pointer-events-none absolute -right-20 -top-20 h-64 w-64 rounded-full border-[28px] border-white/10" />
          <div className="pointer-events-none absolute -bottom-24 -left-16 h-60 w-60 rounded-full bg-white/10 blur-2xl" />
          <div className="relative flex items-center justify-between">
            <span className="inline-flex items-center gap-1.5 rounded-full bg-white/20 px-3 py-1 text-[11px] font-bold tracking-wider backdrop-blur">
              <Leaf className="h-3.5 w-3.5" />
              {poster.badge_text || "ECO AWARENESS"}
            </span>
            <span className="text-xs font-semibold opacity-80">EcoLens AI</span>
          </div>

          <h2 className="mt-5 text-2xl font-extrabold leading-tight tracking-tight sm:text-3xl lg:text-4xl">
            {poster.headline}
          </h2>
          <p className="mt-2 max-w-xl text-sm text-white/90 sm:text-base">{poster.subtitle}</p>

          <div className="mt-6 grid gap-3 sm:grid-cols-2">
            <div className="rounded-2xl bg-white/15 p-4 backdrop-blur-sm">
              <p className="mb-2 text-xs font-extrabold uppercase tracking-wider text-emerald-100">
                {t.doThis}
              </p>
              <ul className="space-y-1.5 text-xs leading-relaxed text-white/95 sm:text-sm">
                {(poster.do_list || []).map((item, i) => (
                  <li key={i}>• {item}</li>
                ))}
              </ul>
            </div>
            <div className="rounded-2xl bg-black/15 p-4 backdrop-blur-sm">
              <p className="mb-2 text-xs font-extrabold uppercase tracking-wider text-rose-100">
                {t.avoidThis}
              </p>
              <ul className="space-y-1.5 text-xs leading-relaxed text-white/95 sm:text-sm">
                {(poster.dont_list || []).map((item, i) => (
                  <li key={i}>• {item}</li>
                ))}
              </ul>
            </div>
          </div>

          {poster.key_stat && (
            <div className="mt-5 rounded-2xl bg-white px-4 py-3 text-center text-xs font-bold text-slate-900 shadow-sm sm:text-sm">
              {poster.key_stat}
            </div>
          )}

          <p className="mt-4 text-center text-xs font-semibold tracking-wide text-white/90">
            {poster.cta}
          </p>
        </div>
      </div>
    </div>
  );
}

function QuizSection({ language, t }) {
  const { isAuthenticated, requireAuth } = useAuth();
  const [topic, setTopic] = useState("");
  const [difficulty, setDifficulty] = useState("easy");
  const [numQ, setNumQ] = useState(5);
  const [quiz, setQuiz] = useState(null);
  const [answers, setAnswers] = useState({});
  const [result, setResult] = useState(null);
  const [attempts, setAttempts] = useState([]);
  const [offTopicMsg, setOffTopicMsg] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    if (!isAuthenticated) {
      setAttempts([]);
      return;
    }
    api
      .getQuizHistory()
      .then((res) => setAttempts(res.attempts || []))
      .catch(() => {});
  }, [isAuthenticated]);

  const startQuiz = async () => {
    if (!requireAuth(t.authReasonLearn)) return;
    setLoading(true);
    setError(null);
    setOffTopicMsg("");
    setResult(null);
    setAnswers({});
    try {
      const res = await api.generateQuiz({
        topic: topic.trim() || t.defQuizTopic,
        difficulty,
        num_questions: Number(numQ),
        language,
      });
      if (res?.off_topic) {
        setQuiz(null);
        setOffTopicMsg(res.message || t.offTopicTitle);
      } else {
        setQuiz(res);
      }
    } catch (err) {
      if (err.code === "AUTH_REQUIRED") {
        requireAuth(t.authReasonLearn);
      } else {
        setError(err);
      }
    } finally {
      setLoading(false);
    }
  };

  const submitQuiz = async () => {
    if (!quiz) return;
    if (!requireAuth(t.authReasonLearn)) return;
    setLoading(true);
    setError(null);
    try {
      const payload = quiz.questions.map((q) => ({
        question_id: q.id,
        selected_index: answers[q.id] ?? 0,
      }));
      const res = await api.submitQuiz({ quiz_id: quiz.quiz_id, answers: payload });
      setResult(res);
      api
        .getQuizHistory()
        .then((h) => setAttempts(h.attempts || []))
        .catch(() => {});
    } catch (err) {
      if (err.code === "AUTH_REQUIRED") {
        requireAuth(t.authReasonLearn);
      } else {
        setError(err);
      }
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="mx-auto max-w-3xl space-y-5">
      <div className="eco-card space-y-4 p-5">
        <div className="grid gap-3 sm:grid-cols-3">
          <input
            value={topic}
            onChange={(e) => setTopic(e.target.value)}
            placeholder={t.defQuizTopic}
            className="eco-input sm:col-span-2"
          />
          <select
            value={difficulty}
            onChange={(e) => setDifficulty(e.target.value)}
            className="eco-input"
          >
            <option value="easy">{t.easy}</option>
            <option value="medium">{t.medium}</option>
            <option value="hard">{t.hard}</option>
          </select>
        </div>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <label className="text-xs font-semibold text-slate-600">
            {t.questionsLabel}
            <select
              value={numQ}
              onChange={(e) => setNumQ(e.target.value)}
              className="ml-2 rounded-xl border border-slate-200 bg-white px-2.5 py-1 text-xs"
            >
              <option value={3}>3</option>
              <option value={5}>5</option>
              <option value={8}>8</option>
            </select>
          </label>
          <button onClick={startQuiz} disabled={loading} className="eco-btn-primary">
            {loading ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : (
              <GraduationCap className="h-4 w-4" />
            )}
            {quiz ? t.newQuiz : t.startQuiz}
          </button>
        </div>
      </div>

      <ErrorBanner error={error} />

      {offTopicMsg && (
        <div className="eco-card flex items-start gap-3 border border-amber-200 bg-amber-50/90 p-4 text-sm text-amber-950">
          <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-amber-600" />
          <div>
            <p className="font-bold">{t.offTopicTitle}</p>
            <p className="mt-0.5 text-xs text-amber-900">{offTopicMsg}</p>
          </div>
        </div>
      )}

      {result && (
        <div className="eco-card animate-fade-up border border-emerald-200 bg-emerald-50/75 p-6 text-center">
          <Award className="mx-auto h-10 w-10 text-emerald-600" />
          <h3 className="mt-2 text-2xl font-extrabold text-emerald-950">
            {t.scoreLabel} {result.score} / {result.total} ({result.percentage}%)
          </h3>
          <div className="mt-4 space-y-2.5 text-left">
            {result.results.map((r, i) => (
              <div
                key={i}
                className={`rounded-2xl border p-3.5 text-xs ${
                  r.is_correct
                    ? "border-emerald-200 bg-white text-emerald-950"
                    : "border-rose-200 bg-rose-50 text-rose-950"
                }`}
              >
                <p className="flex items-center gap-1.5 font-bold">
                  {r.is_correct ? (
                    <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                  ) : (
                    <XCircle className="h-4 w-4 text-rose-600" />
                  )}
                  {r.question}
                </p>
                <p className="mt-1 opacity-85">{r.explanation}</p>
              </div>
            ))}
          </div>
        </div>
      )}

      {quiz && !result && (
        <div className="space-y-4">
          {quiz.questions.map((q, qIdx) => (
            <div key={q.id} className="eco-card p-5">
              <p className="text-sm font-bold text-slate-900">
                <span className="mr-2 text-emerald-600">Q{qIdx + 1}.</span>
                {q.question}
              </p>
              <div className="mt-3 grid gap-2 sm:grid-cols-2">
                {q.options.map((opt, optIdx) => {
                  const active = answers[q.id] === optIdx;
                  return (
                    <button
                      key={optIdx}
                      type="button"
                      onClick={() => setAnswers((prev) => ({ ...prev, [q.id]: optIdx }))}
                      className={`rounded-2xl border px-3.5 py-2.5 text-left text-xs font-medium transition ${
                        active
                          ? "border-emerald-600 bg-emerald-50 text-emerald-900 ring-2 ring-emerald-500/20"
                          : "border-slate-200 bg-white text-slate-700 hover:border-emerald-300"
                      }`}
                    >
                      {opt}
                    </button>
                  );
                })}
              </div>
            </div>
          ))}
          <button
            onClick={submitQuiz}
            disabled={loading || Object.keys(answers).length < quiz.questions.length}
            className="eco-btn-primary w-full"
          >
            {t.submitAnswers} ({Object.keys(answers).length}/{quiz.questions.length})
          </button>
        </div>
      )}

      {attempts.length > 0 && !quiz && (
        <div className="eco-card p-5">
          <h4 className="mb-3 text-sm font-bold text-slate-800">{t.recentScores}</h4>
          <div className="space-y-2">
            {attempts.slice(0, 5).map((a) => (
              <div
                key={a.id}
                className="flex items-center justify-between rounded-2xl bg-slate-50 px-4 py-2.5 text-xs"
              >
                <span className="font-semibold capitalize text-slate-800">
                  {a.topic} ({a.difficulty})
                </span>
                <span className="eco-pill bg-emerald-100 text-emerald-900">
                  {a.score}/{a.total_questions} ({a.percentage}%)
                </span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
