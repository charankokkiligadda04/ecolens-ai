import { useEffect, useState } from "react";
import {
  AlertTriangle,
  BookOpen,
  CalendarCheck,
  CheckCircle2,
  Cpu,
  Leaf,
  Loader2,
  Recycle,
  Sparkles,
  Sprout,
  Trash2,
  X,
} from "lucide-react";
import { api } from "../api/client";
import { CategoryBadge } from "../components/CategoryBadge";
import { ErrorBanner } from "../components/ErrorBanner";
import { MaterialIcon } from "../components/MaterialIcons";
import { useAuth } from "../context/AuthContext";
import { useLanguage } from "../context/LanguageContext";

// The AI can return a nested object where the UI expects text. Turn any value into safe text.
function asText(value, seen = new Set()) {
  if (value === null || value === undefined) return "";
  if (typeof value === "string" || typeof value === "number") return String(value);
  if (typeof value === "boolean") return value ? "Yes" : "No";
  if (typeof value !== "object") return String(value);
  if (seen.has(value)) return "";
  seen.add(value);
  if (Array.isArray(value)) {
    return value.map((v) => asText(v, seen)).filter(Boolean).join(", ");
  }
  if (value.problem || value.fix) {
    return [value.problem && asText(value.problem, seen), value.fix && asText(value.fix, seen)]
      .filter(Boolean)
      .join(" — ");
  }
  return Object.values(value)
    .map((v) => asText(v, seen))
    .filter(Boolean)
    .join(" — ");
}

export function ToolsPage({ initialSub = "guides" }) {
  const { language, t } = useLanguage();
  const [sub, setSub] = useState(initialSub);

  useEffect(() => {
    if (initialSub) setSub(initialSub);
  }, [initialSub]);

  const subTabs = [
    { id: "guides", label: t.subGuides, icon: BookOpen },
    { id: "compost", label: t.subCompost, icon: Sprout },
    { id: "reuse", label: t.subReuse, icon: Recycle },
    { id: "plan", label: t.subPlan, icon: CalendarCheck },
  ];

  return (
    <div className="space-y-6">
      <div className="text-center">
        <h1 className="text-2xl font-extrabold tracking-tight text-emerald-950 sm:text-3xl">
          {t.toolsTitle}
        </h1>
        <p className="mt-1 text-sm text-slate-600">{t.toolsSub}</p>
      </div>

      {/* Clean Inner Pill Switch */}
      <div className="flex flex-wrap justify-center gap-2">
        {subTabs.map((item) => {
          const Icon = item.icon;
          const active = sub === item.id;
          return (
            <button
              key={item.id}
              onClick={() => setSub(item.id)}
              className={`inline-flex items-center gap-1.5 rounded-full px-3.5 py-2 text-xs font-semibold transition sm:gap-2 sm:px-4 sm:text-sm ${
                active
                  ? "bg-emerald-800 text-white shadow-md shadow-emerald-900/15"
                  : "border border-emerald-950/10 bg-white/85 text-slate-600 hover:border-emerald-300 hover:text-emerald-900"
              }`}
            >
              <Icon className="h-4 w-4" />
              {item.label}
            </button>
          );
        })}
      </div>

      {sub === "guides" && <GuidesSection language={language} t={t} />}
      {sub === "compost" && <CompostSection language={language} t={t} />}
      {sub === "reuse" && <ReuseSection language={language} t={t} />}
      {sub === "plan" && <PlanSection language={language} t={t} />}
    </div>
  );
}

const MATERIAL_GRADIENTS = {
  plastic: "from-sky-500 to-blue-600",
  paper: "from-amber-500 to-yellow-600",
  metal: "from-slate-500 to-slate-700",
  glass: "from-teal-500 to-cyan-600",
  organic: "from-emerald-500 to-green-600",
  electronic: "from-orange-500 to-rose-600",
};

function getBinVisual(binName = "") {
  const lower = binName.toLowerCase();
  if (lower.includes("compost")) {
    return { Icon: Sprout, bar: "bg-teal-500", bg: "bg-teal-50", text: "text-teal-800", border: "border-teal-200/80" };
  }
  if (lower.includes("wet") || lower.includes("green") || lower.includes("organic") || lower.includes("bio")) {
    return { Icon: Leaf, bar: "bg-emerald-500", bg: "bg-emerald-50", text: "text-emerald-800", border: "border-emerald-200/80" };
  }
  if (lower.includes("dry") || lower.includes("blue") || lower.includes("recycl")) {
    return { Icon: Recycle, bar: "bg-sky-500", bg: "bg-sky-50", text: "text-sky-800", border: "border-sky-200/80" };
  }
  if (lower.includes("e-waste") || lower.includes("electron") || lower.includes("orange")) {
    return { Icon: Cpu, bar: "bg-amber-500", bg: "bg-amber-50", text: "text-amber-800", border: "border-amber-200/80" };
  }
  if (lower.includes("hazard") || lower.includes("red") || lower.includes("toxic")) {
    return { Icon: AlertTriangle, bar: "bg-rose-500", bg: "bg-rose-50", text: "text-rose-800", border: "border-rose-200/80" };
  }
  return { Icon: Trash2, bar: "bg-slate-400", bg: "bg-slate-50", text: "text-slate-700", border: "border-slate-200/80" };
}

function GuidesSection({ language, t }) {
  const [guides, setGuides] = useState([]);
  const [selected, setSelected] = useState(null);
  const [translating, setTranslating] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    api
      .listGuides()
      .then((res) => setGuides(res.guides || []))
      .catch((err) => setError(err))
      .finally(() => setLoading(false));
  }, []);

  const openGuide = async (key, lang = language) => {
    setError(null);
    setSelected({ key, title: t[`guide_${key}_title`] || key, sections: [], source: "" });
    setTranslating(true);
    try {
      const detail = await api.getGuide(key, lang);
      setSelected(detail);
    } catch (err) {
      setError(err);
      setSelected(null);
    } finally {
      setTranslating(false);
    }
  };

  // If the user switches language while a guide modal is open, re-translate it cleanly
  useEffect(() => {
    if (selected?.key && selected.language && selected.language !== language) {
      openGuide(selected.key, language);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [language]);

  if (loading) {
    return (
      <div className="flex justify-center py-12 text-emerald-700">
        <Loader2 className="h-6 w-6 animate-spin" />
      </div>
    );
  }

  return (
    <div className="space-y-5">
      <ErrorBanner error={error} />
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {guides.map((g) => {
          const grad = MATERIAL_GRADIENTS[g.key] || "from-emerald-500 to-teal-700";
          const localTitle = t[`guide_${g.key}_title`] || g.title;
          const localDesc = t[`guide_${g.key}_desc`] || g.summary;
          return (
            <button
              key={g.key}
              onClick={() => openGuide(g.key)}
              className="eco-card-hover group overflow-hidden text-left"
            >
              <div className={`h-1.5 w-full bg-gradient-to-r ${grad}`} />
              <div className="flex items-start gap-4 p-5">
                <MaterialIcon
                  material={g.key}
                  className="h-16 w-16 shrink-0 drop-shadow-sm transition-transform duration-300 group-hover:-rotate-3 group-hover:scale-105"
                />
                <div className="min-w-0 flex-1">
                  <CategoryBadge category={g.category} />
                  <h3 className="mt-2.5 text-lg font-extrabold text-slate-900 group-hover:text-emerald-800">
                    {localTitle}
                  </h3>
                  <p className="mt-1 text-xs leading-relaxed text-slate-600">{localDesc}</p>
                  <span className="mt-3 inline-flex items-center gap-1 text-xs font-bold text-emerald-700">
                    {t.readGuide}
                  </span>
                </div>
              </div>
            </button>
          );
        })}
      </div>

      {/* Guide Reader Modal */}
      {selected && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/35 p-4 backdrop-blur-sm">
          <div className="max-h-[85vh] w-full max-w-2xl overflow-y-auto rounded-3xl bg-white p-6 shadow-2xl">
            <div className="mb-4 flex items-center justify-between gap-3 border-b border-slate-100 pb-4">
              <div className="flex items-center gap-3.5">
                <MaterialIcon material={selected.key} className="h-12 w-12 shrink-0" />
                <div>
                  <h2 className="text-xl font-extrabold text-emerald-950">
                    {selected.title || t[`guide_${selected.key}_title`] || selected.key}
                    {language === "en" && !String(selected.title || "").toLowerCase().includes("guide")
                      ? ` ${t.wasteGuideSuffix}`
                      : ""}
                  </h2>
                  {selected.source && (
                    <p className="text-xs text-slate-400">
                      {t.sourceLabel} {selected.source}
                    </p>
                  )}
                </div>
              </div>
              <button
                onClick={() => setSelected(null)}
                className="rounded-xl p-2 text-slate-500 hover:bg-slate-100"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            {translating ? (
              <div className="flex flex-col items-center justify-center gap-3 py-12 text-emerald-700">
                <Loader2 className="h-7 w-7 animate-spin" />
                <p className="text-sm font-semibold">{t.translatingGuide}</p>
              </div>
            ) : (
              <div className="space-y-4">
                {(selected.sections || []).map((sec, idx) => (
                  <div key={idx} className="rounded-2xl bg-slate-50/80 p-4">
                    <h3 className="text-sm font-bold text-emerald-900">{sec.heading}</h3>
                    <p className="mt-1.5 whitespace-pre-wrap text-sm leading-relaxed text-slate-700">
                      {String(sec.body || "")
                        .replace(/^###\s*/gm, "")
                        .replace(/\*\*/g, "")}
                    </p>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}

function CompostSection({ language, t }) {
  const { requireAuth } = useAuth();
  const [space, setSpace] = useState("balcony");
  const [wastes, setWastes] = useState("");
  const [loading, setLoading] = useState(false);
  const [data, setData] = useState(null);
  const [offTopicMsg, setOffTopicMsg] = useState("");
  const [error, setError] = useState(null);

  const handleGenerate = async (e) => {
    e.preventDefault();
    if (!requireAuth(t.authReasonTools)) return;
    setLoading(true);
    setError(null);
    setOffTopicMsg("");
    try {
      const list = wastes
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean);
      const res = await api.generateComposting({
        waste_types: list.length ? list : [t.defCompostWastes],
        living_space: space,
        language,
      });
      if (res?.off_topic) {
        setData(null);
        setOffTopicMsg(res.message || t.offTopicTitle);
      } else {
        setData(res);
      }
    } catch (err) {
      if (err.code === "AUTH_REQUIRED") {
        requireAuth(t.authReasonTools);
      } else {
        setError(err);
      }
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="mx-auto max-w-3xl space-y-5">
      <form onSubmit={handleGenerate} className="eco-card space-y-4 p-5 sm:p-6">
        <div className="grid gap-4 sm:grid-cols-2">
          <div>
            <label className="mb-1.5 block text-xs font-bold uppercase tracking-wide text-slate-500">
              {t.livingSpace}
            </label>
            <select
              value={space}
              onChange={(e) => setSpace(e.target.value)}
              className="eco-input"
            >
              <option value="balcony">{t.balcony}</option>
              <option value="apartment">{t.apartment}</option>
              <option value="terrace">{t.terrace}</option>
              <option value="garden">{t.garden}</option>
            </select>
          </div>
          <div>
            <label className="mb-1.5 block text-xs font-bold uppercase tracking-wide text-slate-500">
              {t.organicScrapsLabel}
            </label>
            <input
              value={wastes}
              onChange={(e) => setWastes(e.target.value)}
              placeholder={t.defCompostWastes}
              className="eco-input"
            />
          </div>
        </div>
        <button type="submit" disabled={loading} className="eco-btn-primary w-full sm:w-auto">
          {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Sprout className="h-4 w-4" />}
          {t.genCompostBtn}
        </button>
      </form>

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

      {data && (
        <div className="eco-card animate-fade-up space-y-5 p-6">
          <div>
            <h3 className="text-xl font-extrabold text-emerald-950">{asText(data.title)}</h3>
            <div className="mt-2 flex flex-wrap gap-2">
              <span className="eco-pill bg-emerald-50 text-emerald-800">
                {t.methodLabel} {asText(data.recommended_method)}
              </span>
              <span className="eco-pill bg-sky-50 text-sky-800">
                {t.readyInLabel} {asText(data.estimated_days)}
              </span>
              <span className="eco-pill bg-amber-50 text-amber-800">
                {t.ratioLabel} {asText(data.greens_browns_ratio)}
              </span>
            </div>
          </div>

          <div className="grid gap-4 md:grid-cols-2">
            <div className="rounded-2xl bg-slate-50 p-4">
              <h4 className="mb-2 text-xs font-bold uppercase tracking-wide text-slate-600">
                {t.stepSetup}
              </h4>
              <ol className="space-y-1.5 text-sm text-slate-700">
                {(data.steps || []).map((st, i) => (
                  <li key={i} className="flex gap-2">
                    <span className="font-bold text-emerald-700">{i + 1}.</span>
                    <span>{asText(st)}</span>
                  </li>
                ))}
              </ol>
            </div>
            <div className="space-y-3">
              <div className="rounded-2xl bg-rose-50/80 p-4">
                <h4 className="mb-2 text-xs font-bold uppercase tracking-wide text-rose-700">
                  {t.avoidAdding}
                </h4>
                <ul className="space-y-1 text-xs text-rose-900">
                  {(data.avoid_items || []).map((a, i) => (
                    <li key={i}>• {asText(a)}</li>
                  ))}
                </ul>
              </div>
              {(data.troubleshooting || []).length > 0 && (
                <div className="rounded-2xl bg-amber-50/80 p-4">
                  <h4 className="mb-2 text-xs font-bold uppercase tracking-wide text-amber-800">
                    {t.troubleshooting}
                  </h4>
                  <div className="space-y-1.5 text-xs text-amber-950">
                    {data.troubleshooting.map((tr, i) => {
                      const isObj = tr && typeof tr === "object";
                      const problem = asText(isObj ? (tr.problem ?? tr.issue ?? tr.name ?? tr) : tr);
                      const fix = asText(isObj ? (tr.fix ?? tr.solution ?? tr.action ?? "") : "");
                      return (
                        <p key={i}>
                          <strong>{problem}:</strong> {fix}
                        </p>
                      );
                    })}
                  </div>
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

function ReuseSection({ language, t }) {
  const { requireAuth } = useAuth();
  const [item, setItem] = useState("");
  const [skill, setSkill] = useState("easy");
  const [loading, setLoading] = useState(false);
  const [data, setData] = useState(null);
  const [offTopicMsg, setOffTopicMsg] = useState("");
  const [error, setError] = useState(null);

  const handleGenerate = async (e) => {
    e.preventDefault();
    if (!item.trim()) return;
    if (!requireAuth(t.authReasonTools)) return;
    setLoading(true);
    setError(null);
    setOffTopicMsg("");
    try {
      const res = await api.generateReuse({ item: item.trim(), skill_level: skill, language });
      if (res?.off_topic) {
        setData(null);
        setOffTopicMsg(res.message || t.offTopicTitle);
      } else {
        setData(res);
      }
    } catch (err) {
      if (err.code === "AUTH_REQUIRED") {
        requireAuth(t.authReasonTools);
      } else {
        setError(err);
      }
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="mx-auto max-w-4xl space-y-5">
      <form onSubmit={handleGenerate} className="eco-card flex flex-col gap-3 p-5 sm:flex-row sm:items-end">
        <div className="flex-1">
          <label className="mb-1.5 block text-xs font-bold uppercase tracking-wide text-slate-500">
            {t.itemToUpcycle}
          </label>
          <input
            value={item}
            onChange={(e) => setItem(e.target.value)}
            placeholder={t.itemUpcyclePlaceholder}
            className="eco-input"
          />
        </div>
        <div>
          <label className="mb-1.5 block text-xs font-bold uppercase tracking-wide text-slate-500">
            {t.difficulty}
          </label>
          <select value={skill} onChange={(e) => setSkill(e.target.value)} className="eco-input">
            <option value="easy">{t.easy}</option>
            <option value="medium">{t.medium}</option>
            <option value="hard">{t.hard}</option>
          </select>
        </div>
        <button type="submit" disabled={loading || !item.trim()} className="eco-btn-primary shrink-0">
          {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Sparkles className="h-4 w-4" />}
          {t.getDiyIdeas}
        </button>
      </form>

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

      {data?.ideas && (
        <div className="grid gap-4 md:grid-cols-2">
          {data.ideas.map((idea, idx) => (
            <article key={idx} className="eco-card-hover animate-fade-up flex flex-col justify-between p-5">
              <div>
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <span className="flex h-8 w-8 items-center justify-center rounded-xl bg-gradient-to-br from-emerald-500 to-teal-600 text-white shadow-sm">
                      <Recycle className="h-4 w-4" />
                    </span>
                    <span className="eco-pill bg-emerald-50 text-emerald-800 capitalize">
                      {asText(idea.difficulty)}
                    </span>
                  </div>
                  <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-[11px] font-semibold text-slate-600">
                    {asText(idea.time_needed)}
                  </span>
                </div>
                <h3 className="mt-3 text-lg font-extrabold text-slate-900">{asText(idea.title)}</h3>
                <p className="mt-1.5 rounded-xl bg-slate-50 px-3 py-1.5 text-xs text-slate-600">
                  <strong className="text-slate-800">{t.needLabel}</strong> {asText(idea.materials_needed)}
                </p>
                <ol className="mt-3 space-y-1.5 text-sm text-slate-700">
                  {(idea.steps || []).map((st, i) => (
                    <li key={i} className="flex gap-2">
                      <span className="mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-emerald-600/10 text-[10px] font-bold text-emerald-800">
                        {i + 1}
                      </span>
                      <span className="leading-snug">{asText(st)}</span>
                    </li>
                  ))}
                </ol>
              </div>
              {idea.impact_note && (
                <p className="mt-4 rounded-xl border border-emerald-200/70 bg-emerald-50/75 px-3 py-2 text-xs font-medium text-emerald-950">
                  🌱 {asText(idea.impact_note)}
                </p>
              )}
            </article>
          ))}
        </div>
      )}
    </div>
  );
}

function PlanSection({ language, t }) {
  const { isAuthenticated, requireAuth } = useAuth();
  const [size, setSize] = useState(4);
  const [space, setSpace] = useState("apartment");
  const [challenges, setChallenges] = useState("");
  const [compost, setCompost] = useState(true);
  const [loading, setLoading] = useState(false);
  const [planRes, setPlanRes] = useState(null);
  const [savedPlans, setSavedPlans] = useState([]);
  const [error, setError] = useState(null);

  useEffect(() => {
    if (!isAuthenticated) {
      setSavedPlans([]);
      return;
    }
    api
      .listPlans()
      .then((res) => setSavedPlans(res.plans || []))
      .catch(() => {});
  }, [isAuthenticated]);

  const handleCreate = async (e) => {
    e.preventDefault();
    if (!requireAuth(t.authReasonTools)) return;
    setLoading(true);
    setError(null);
    try {
      const list = challenges
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean);
      const res = await api.createHouseholdPlan({
        household_size: Number(size),
        living_space: space,
        primary_waste_challenges: list.length ? list : [t.defPlanChallenges],
        has_compost_interest: compost,
        language,
      });
      setPlanRes(res.plan);
      api
        .listPlans()
        .then((p) => setSavedPlans(p.plans || []))
        .catch(() => {});
    } catch (err) {
      if (err.code === "AUTH_REQUIRED") {
        requireAuth(t.authReasonTools);
      } else {
        setError(err);
      }
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="mx-auto max-w-4xl space-y-5">
      <form onSubmit={handleCreate} className="eco-card space-y-4 p-5 sm:p-6">
        <div className="grid gap-4 sm:grid-cols-3">
          <div>
            <label className="mb-1.5 block text-xs font-bold uppercase tracking-wide text-slate-500">
              {t.familySize}
            </label>
            <input
              type="number"
              min={1}
              max={25}
              value={size}
              onChange={(e) => setSize(e.target.value)}
              className="eco-input"
            />
          </div>
          <div>
            <label className="mb-1.5 block text-xs font-bold uppercase tracking-wide text-slate-500">
              {t.homeType}
            </label>
            <select value={space} onChange={(e) => setSpace(e.target.value)} className="eco-input">
              <option value="apartment">{t.apartment}</option>
              <option value="independent">{t.independent}</option>
              <option value="hostel">{t.hostel}</option>
            </select>
          </div>
          <label className="flex cursor-pointer items-center gap-2.5 self-end rounded-2xl border border-slate-200 bg-white px-4 py-3 text-sm font-medium text-slate-700">
            <input
              type="checkbox"
              checked={compost}
              onChange={(e) => setCompost(e.target.checked)}
              className="h-4 w-4 accent-emerald-600"
            />
            {t.compostInterest}
          </label>
        </div>
        <div>
          <label className="mb-1.5 block text-xs font-bold uppercase tracking-wide text-slate-500">
            {t.mainChallenges}
          </label>
          <input
            value={challenges}
            onChange={(e) => setChallenges(e.target.value)}
            placeholder={t.defPlanChallenges}
            className="eco-input"
          />
        </div>
        <button type="submit" disabled={loading} className="eco-btn-primary">
          {loading ? (
            <Loader2 className="h-4 w-4 animate-spin" />
          ) : (
            <CalendarCheck className="h-4 w-4" />
          )}
          {t.createPlanBtn}
        </button>
      </form>

      <ErrorBanner error={error} />

      {planRes && (
        <div className="eco-card animate-fade-up space-y-5 p-6">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="text-xl font-extrabold text-emerald-950">{asText(planRes.title)}</h3>
            {planRes.estimated_diversion_target && (
              <span className="eco-pill bg-emerald-100 text-emerald-900">
                {t.targetLabel} {planRes.estimated_diversion_target}
              </span>
            )}
          </div>
          <div className="grid gap-3.5 sm:grid-cols-2 lg:grid-cols-3">
            {(planRes.bin_setup || []).map((b, i) => {
              const vis = getBinVisual(b.bin);
              const BinIcon = vis.Icon;
              return (
                <div
                  key={i}
                  className={`overflow-hidden rounded-2xl border ${vis.border} bg-white/95 shadow-sm transition hover:-translate-y-0.5 hover:shadow-md`}
                >
                  <div className={`h-1.5 w-full ${vis.bar}`} />
                  <div className="p-4">
                    <div className="flex items-center gap-2.5">
                      <span className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-xl ${vis.bg} ${vis.text}`}>
                        <BinIcon className="h-4.5 w-4.5 h-[18px] w-[18px]" />
                      </span>
                      <div className="min-w-0">
                        <p className="truncate text-sm font-extrabold text-slate-900">{asText(b.bin)}</p>
                        <p className={`text-[11px] font-semibold capitalize ${vis.text}`}>
                          {asText(b.location)}
                        </p>
                      </div>
                    </div>
                    <p className="mt-2.5 text-xs leading-relaxed text-slate-600">{asText(b.what_goes_in)}</p>
                  </div>
                </div>
              );
            })}
          </div>
          <div className="grid gap-4 md:grid-cols-2">
            <div className="rounded-2xl bg-emerald-50/50 p-4">
              <h4 className="mb-2 text-xs font-bold uppercase text-emerald-900">{t.dailyRoutine}</h4>
              <ul className="space-y-1.5 text-sm text-slate-700">
                {(planRes.daily_routine || []).map((r, i) => (
                  <li key={i} className="flex gap-2">
                    <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600" />
                    {asText(r)}
                  </li>
                ))}
              </ul>
            </div>
            <div className="rounded-2xl bg-sky-50/50 p-4">
              <h4 className="mb-2 text-xs font-bold uppercase text-sky-900">{t.weeklyGoals}</h4>
              <ul className="space-y-1.5 text-sm text-slate-700">
                {[...(planRes.weekly_routine || []), ...(planRes.reduction_goals || [])].map(
                  (r, i) => (
                    <li key={i} className="flex gap-2">
                      <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-sky-500" />
                      {asText(r)}
                    </li>
                  )
                )}
              </ul>
            </div>
          </div>
        </div>
      )}

      {savedPlans.length > 0 && !planRes && (
        <div className="eco-card p-5">
          <h4 className="mb-3 text-sm font-bold text-slate-800">{t.savedPlans}</h4>
          <div className="space-y-2">
            {savedPlans.map((p) => (
              <button
                key={p.id}
                onClick={() => setPlanRes(p.plan_json)}
                className="flex w-full items-center justify-between rounded-2xl border border-slate-100 bg-slate-50 px-4 py-3 text-left text-sm transition hover:border-emerald-200 hover:bg-emerald-50/50"
              >
                <span className="font-semibold text-slate-800">
                  {p.plan_json?.title || `${p.living_space} plan (${p.household_size})`}
                </span>
                <span className="text-xs font-medium text-emerald-700">{t.viewArrow}</span>
              </button>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
