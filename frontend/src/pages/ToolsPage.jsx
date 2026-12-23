import { useEffect, useState } from "react";
import {
  BookOpen,
  CalendarCheck,
  CheckCircle2,
  Loader2,
  Recycle,
  Sparkles,
  Sprout,
  X,
} from "lucide-react";
import { api } from "../api/client";
import { CategoryBadge } from "../components/CategoryBadge";
import { ErrorBanner } from "../components/ErrorBanner";
import { useLanguage } from "../context/LanguageContext";

const SUB_TABS = [
  { id: "guides", label: "Material Guides", icon: BookOpen },
  { id: "compost", label: "Composting", icon: Sprout },
  { id: "reuse", label: "DIY Reuse", icon: Recycle },
  { id: "plan", label: "Household Plan", icon: CalendarCheck },
];

export function ToolsPage() {
  const { language } = useLanguage();
  const [sub, setSub] = useState("guides");

  return (
    <div className="space-y-6">
      <div className="text-center">
        <h1 className="text-2xl font-extrabold tracking-tight text-emerald-950 sm:text-3xl">
          Eco-Tools & Reference Guides
        </h1>
        <p className="mt-1 text-sm text-slate-600">
          Learn materials, start composting, upcycle everyday items, or plan your home bins.
        </p>
      </div>

      {/* Clean Inner Pill Switch */}
      <div className="flex flex-wrap justify-center gap-2">
        {SUB_TABS.map((item) => {
          const Icon = item.icon;
          const active = sub === item.id;
          return (
            <button
              key={item.id}
              onClick={() => setSub(item.id)}
              className={`inline-flex items-center gap-2 rounded-full px-4 py-2 text-sm font-semibold transition ${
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

      {sub === "guides" && <GuidesSection />}
      {sub === "compost" && <CompostSection language={language} />}
      {sub === "reuse" && <ReuseSection language={language} />}
      {sub === "plan" && <PlanSection language={language} />}
    </div>
  );
}

const MATERIAL_GRADIENTS = {
  plastic: "from-sky-500 to-blue-700",
  paper: "from-amber-500 to-orange-600",
  metal: "from-slate-500 to-slate-800",
  glass: "from-cyan-500 to-teal-700",
  organic: "from-emerald-500 to-green-700",
  electronic: "from-orange-500 to-rose-600",
};

function GuidesSection() {
  const [guides, setGuides] = useState([]);
  const [selected, setSelected] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    api
      .listGuides()
      .then((res) => setGuides(res.guides || []))
      .catch((err) => setError(err))
      .finally(() => setLoading(false));
  }, []);

  const openGuide = async (key) => {
    try {
      const detail = await api.getGuide(key);
      setSelected(detail);
    } catch (err) {
      setError(err);
    }
  };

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
          return (
            <button
              key={g.key}
              onClick={() => openGuide(g.key)}
              className="eco-card-hover group overflow-hidden text-left"
            >
              <div className={`h-2 w-full bg-gradient-to-r ${grad}`} />
              <div className="p-5">
                <div className="flex items-center justify-between gap-2">
                  <CategoryBadge category={g.category} />
                  <span
                    className={`flex h-9 w-9 items-center justify-center rounded-2xl bg-gradient-to-br ${grad} text-white shadow-sm transition-transform duration-300 group-hover:scale-110`}
                  >
                    <BookOpen className="h-4 w-4" />
                  </span>
                </div>
                <h3 className="mt-4 text-lg font-extrabold text-slate-900 group-hover:text-emerald-800">
                  {g.title}
                </h3>
                <p className="mt-1 text-xs leading-relaxed text-slate-600">{g.summary}</p>
                <span className="mt-4 inline-flex items-center gap-1 text-xs font-bold text-emerald-700">
                  Read guide →
                </span>
              </div>
            </button>
          );
        })}
      </div>

      {/* Guide Reader Modal */}
      {selected && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/35 p-4 backdrop-blur-sm">
          <div className="max-h-[85vh] w-full max-w-2xl overflow-y-auto rounded-3xl bg-white p-6 shadow-2xl">
            <div className="mb-4 flex items-center justify-between border-b border-slate-100 pb-3">
              <div>
                <h2 className="text-xl font-extrabold capitalize text-emerald-950">
                  {selected.key} Waste Guide
                </h2>
                <p className="text-xs text-slate-400">Source: {selected.source}</p>
              </div>
              <button
                onClick={() => setSelected(null)}
                className="rounded-xl p-2 text-slate-500 hover:bg-slate-100"
              >
                <X className="h-5 w-5" />
              </button>
            </div>
            <div className="space-y-4">
              {(selected.sections || []).map((sec, idx) => (
                <div key={idx} className="rounded-2xl bg-slate-50/80 p-4">
                  <h3 className="text-sm font-bold text-emerald-900">{sec.heading}</h3>
                  <p className="mt-1.5 whitespace-pre-wrap text-sm leading-relaxed text-slate-700">
                    {sec.body.replace(/\*\*/g, "")}
                  </p>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

function CompostSection({ language }) {
  const [space, setSpace] = useState("balcony");
  const [wastes, setWastes] = useState("vegetable peels, fruit peels, tea leaves, coffee grounds");
  const [loading, setLoading] = useState(false);
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);

  const handleGenerate = async (e) => {
    e.preventDefault();
    setLoading(true);
    setError(null);
    try {
      const list = wastes
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean);
      const res = await api.generateComposting({
        waste_types: list.length ? list : ["kitchen vegetable scraps"],
        living_space: space,
        language,
      });
      setData(res);
    } catch (err) {
      setError(err);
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
              Living Space
            </label>
            <select
              value={space}
              onChange={(e) => setSpace(e.target.value)}
              className="eco-input"
            >
              <option value="balcony">Balcony</option>
              <option value="apartment">Apartment (Indoor)</option>
              <option value="terrace">Terrace / Rooftop</option>
              <option value="garden">Garden / Backyard</option>
            </select>
          </div>
          <div>
            <label className="mb-1.5 block text-xs font-bold uppercase tracking-wide text-slate-500">
              Organic Scraps (comma-separated)
            </label>
            <input
              value={wastes}
              onChange={(e) => setWastes(e.target.value)}
              className="eco-input"
            />
          </div>
        </div>
        <button type="submit" disabled={loading} className="eco-btn-primary w-full sm:w-auto">
          {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Sprout className="h-4 w-4" />}
          Generate Composting Guide
        </button>
      </form>

      <ErrorBanner error={error} />

      {data && (
        <div className="eco-card animate-fade-up space-y-5 p-6">
          <div>
            <h3 className="text-xl font-extrabold text-emerald-950">{data.title}</h3>
            <div className="mt-2 flex flex-wrap gap-2">
              <span className="eco-pill bg-emerald-50 text-emerald-800">
                Method: {data.recommended_method}
              </span>
              <span className="eco-pill bg-sky-50 text-sky-800">
                Ready in: {data.estimated_days}
              </span>
              <span className="eco-pill bg-amber-50 text-amber-800">
                Ratio: {data.greens_browns_ratio}
              </span>
            </div>
          </div>

          <div className="grid gap-4 md:grid-cols-2">
            <div className="rounded-2xl bg-slate-50 p-4">
              <h4 className="mb-2 text-xs font-bold uppercase tracking-wide text-slate-600">
                Step-by-Step Setup
              </h4>
              <ol className="space-y-1.5 text-sm text-slate-700">
                {(data.steps || []).map((st, i) => (
                  <li key={i} className="flex gap-2">
                    <span className="font-bold text-emerald-700">{i + 1}.</span>
                    <span>{st}</span>
                  </li>
                ))}
              </ol>
            </div>
            <div className="space-y-3">
              <div className="rounded-2xl bg-rose-50/80 p-4">
                <h4 className="mb-2 text-xs font-bold uppercase tracking-wide text-rose-700">
                  Avoid Adding
                </h4>
                <ul className="space-y-1 text-xs text-rose-900">
                  {(data.avoid_items || []).map((a, i) => (
                    <li key={i}>• {a}</li>
                  ))}
                </ul>
              </div>
              {(data.troubleshooting || []).length > 0 && (
                <div className="rounded-2xl bg-amber-50/80 p-4">
                  <h4 className="mb-2 text-xs font-bold uppercase tracking-wide text-amber-800">
                    Troubleshooting
                  </h4>
                  <div className="space-y-1.5 text-xs text-amber-950">
                    {data.troubleshooting.map((tr, i) => (
                      <p key={i}>
                        <strong>{tr.problem}:</strong> {tr.fix}
                      </p>
                    ))}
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

function ReuseSection({ language }) {
  const [item, setItem] = useState("plastic water bottles");
  const [skill, setSkill] = useState("easy");
  const [loading, setLoading] = useState(false);
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);

  const handleGenerate = async (e) => {
    e.preventDefault();
    if (!item.trim()) return;
    setLoading(true);
    setError(null);
    try {
      const res = await api.generateReuse({ item: item.trim(), skill_level: skill, language });
      setData(res);
    } catch (err) {
      setError(err);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="mx-auto max-w-4xl space-y-5">
      <form onSubmit={handleGenerate} className="eco-card flex flex-col gap-3 p-5 sm:flex-row sm:items-end">
        <div className="flex-1">
          <label className="mb-1.5 block text-xs font-bold uppercase tracking-wide text-slate-500">
            Household Item to Upcycle
          </label>
          <input
            value={item}
            onChange={(e) => setItem(e.target.value)}
            placeholder="e.g., glass jam jars, cardboard shoe box, old t-shirt"
            className="eco-input"
          />
        </div>
        <div>
          <label className="mb-1.5 block text-xs font-bold uppercase tracking-wide text-slate-500">
            Difficulty
          </label>
          <select value={skill} onChange={(e) => setSkill(e.target.value)} className="eco-input">
            <option value="easy">Easy</option>
            <option value="medium">Medium</option>
            <option value="hard">Hard</option>
          </select>
        </div>
        <button type="submit" disabled={loading} className="eco-btn-primary shrink-0">
          {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Sparkles className="h-4 w-4" />}
          Get DIY Ideas
        </button>
      </form>

      <ErrorBanner error={error} />

      {data?.ideas && (
        <div className="grid gap-4 md:grid-cols-2">
          {data.ideas.map((idea, idx) => (
            <article key={idx} className="eco-card animate-fade-up flex flex-col justify-between p-5">
              <div>
                <div className="flex items-center justify-between gap-2">
                  <span className="eco-pill bg-emerald-50 text-emerald-800 capitalize">
                    {idea.difficulty}
                  </span>
                  <span className="text-xs font-medium text-slate-500">{idea.time_needed}</span>
                </div>
                <h3 className="mt-3 text-lg font-bold text-slate-900">{idea.title}</h3>
                <p className="mt-2 text-xs text-slate-500">
                  <strong>Need:</strong> {(idea.materials_needed || []).join(", ")}
                </p>
                <ol className="mt-3 space-y-1 text-sm text-slate-700">
                  {(idea.steps || []).map((st, i) => (
                    <li key={i}>
                      <span className="font-semibold text-emerald-700">{i + 1}.</span> {st}
                    </li>
                  ))}
                </ol>
              </div>
              {idea.impact_note && (
                <p className="mt-4 rounded-xl bg-emerald-50/70 px-3 py-2 text-xs font-medium text-emerald-900">
                  {idea.impact_note}
                </p>
              )}
            </article>
          ))}
        </div>
      )}
    </div>
  );
}

function PlanSection({ language }) {
  const [size, setSize] = useState(4);
  const [space, setSpace] = useState("apartment");
  const [challenges, setChallenges] = useState("plastic snack wrappers, mixing wet and dry waste");
  const [compost, setCompost] = useState(true);
  const [loading, setLoading] = useState(false);
  const [planRes, setPlanRes] = useState(null);
  const [savedPlans, setSavedPlans] = useState([]);
  const [error, setError] = useState(null);

  useEffect(() => {
    api
      .listPlans()
      .then((res) => setSavedPlans(res.plans || []))
      .catch(() => {});
  }, []);

  const handleCreate = async (e) => {
    e.preventDefault();
    setLoading(true);
    setError(null);
    try {
      const res = await api.createHouseholdPlan({
        household_size: Number(size),
        living_space: space,
        primary_waste_challenges: challenges
          .split(",")
          .map((s) => s.trim())
          .filter(Boolean),
        has_compost_interest: compost,
        language,
      });
      setPlanRes(res.plan);
      api
        .listPlans()
        .then((p) => setSavedPlans(p.plans || []))
        .catch(() => {});
    } catch (err) {
      setError(err);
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
              Family Size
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
              Home Type
            </label>
            <select value={space} onChange={(e) => setSpace(e.target.value)} className="eco-input">
              <option value="apartment">Apartment</option>
              <option value="independent">Independent House</option>
              <option value="hostel">Hostel / Shared Room</option>
            </select>
          </div>
          <label className="flex cursor-pointer items-center gap-2.5 self-end rounded-2xl border border-slate-200 bg-white px-4 py-3 text-sm font-medium text-slate-700">
            <input
              type="checkbox"
              checked={compost}
              onChange={(e) => setCompost(e.target.checked)}
              className="h-4 w-4 accent-emerald-600"
            />
            Interested in composting
          </label>
        </div>
        <div>
          <label className="mb-1.5 block text-xs font-bold uppercase tracking-wide text-slate-500">
            Main Challenges
          </label>
          <input
            value={challenges}
            onChange={(e) => setChallenges(e.target.value)}
            className="eco-input"
          />
        </div>
        <button type="submit" disabled={loading} className="eco-btn-primary">
          {loading ? (
            <Loader2 className="h-4 w-4 animate-spin" />
          ) : (
            <CalendarCheck className="h-4 w-4" />
          )}
          Create Household Plan
        </button>
      </form>

      <ErrorBanner error={error} />

      {planRes && (
        <div className="eco-card animate-fade-up space-y-5 p-6">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="text-xl font-extrabold text-emerald-950">{planRes.title}</h3>
            {planRes.estimated_diversion_target && (
              <span className="eco-pill bg-emerald-100 text-emerald-900">
                Target: {planRes.estimated_diversion_target}
              </span>
            )}
          </div>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {(planRes.bin_setup || []).map((b, i) => (
              <div key={i} className="rounded-2xl border border-slate-100 bg-slate-50/80 p-3.5">
                <p className="text-sm font-bold text-slate-900">{b.bin}</p>
                <p className="text-[11px] font-semibold text-emerald-700">{b.location}</p>
                <p className="mt-1 text-xs text-slate-600">{b.what_goes_in}</p>
              </div>
            ))}
          </div>
          <div className="grid gap-4 md:grid-cols-2">
            <div className="rounded-2xl bg-emerald-50/50 p-4">
              <h4 className="mb-2 text-xs font-bold uppercase text-emerald-900">Daily Routine</h4>
              <ul className="space-y-1.5 text-sm text-slate-700">
                {(planRes.daily_routine || []).map((r, i) => (
                  <li key={i} className="flex gap-2">
                    <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600" />
                    {r}
                  </li>
                ))}
              </ul>
            </div>
            <div className="rounded-2xl bg-sky-50/50 p-4">
              <h4 className="mb-2 text-xs font-bold uppercase text-sky-900">Weekly & Reduction Goals</h4>
              <ul className="space-y-1.5 text-sm text-slate-700">
                {[...(planRes.weekly_routine || []), ...(planRes.reduction_goals || [])].map(
                  (r, i) => (
                    <li key={i} className="flex gap-2">
                      <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-sky-500" />
                      {r}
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
          <h4 className="mb-3 text-sm font-bold text-slate-800">Saved Household Plans</h4>
          <div className="space-y-2">
            {savedPlans.map((p) => (
              <button
                key={p.id}
                onClick={() => setPlanRes(p.plan_json)}
                className="flex w-full items-center justify-between rounded-2xl border border-slate-100 bg-slate-50 px-4 py-3 text-left text-sm transition hover:border-emerald-200 hover:bg-emerald-50/50"
              >
                <span className="font-semibold text-slate-800">
                  {p.plan_json?.title || `${p.living_space} plan (${p.household_size} people)`}
                </span>
                <span className="text-xs font-medium text-emerald-700">View →</span>
              </button>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
