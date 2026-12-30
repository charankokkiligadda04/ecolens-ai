import { useEffect, useState } from "react";
import {
  Area,
  AreaChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  AlertTriangle,
  Leaf,
  Loader2,
  Lock,
  MessageCircle,
  Search,
  Sparkles,
  Trash2,
} from "lucide-react";
import { api } from "../api/client";
import { CategoryBadge } from "../components/CategoryBadge";
import { useAuth } from "../context/AuthContext";
import { useLanguage } from "../context/LanguageContext";
import { useTheme } from "../context/ThemeContext";
import { CATEGORY_STYLES, formatRelativeDate } from "../utils/imageAndMeta";

export function InsightsPage({ onAskChat }) {
  const { language, t } = useLanguage();
  const { isDark } = useTheme();
  const { isAuthenticated, openLogin, openSignup } = useAuth();
  const [period, setPeriod] = useState("weekly");
  const [summary, setSummary] = useState(null);
  const [history, setHistory] = useState([]);
  const [categoryFilter, setCategoryFilter] = useState("");
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(false);

  const loadData = async () => {
    if (!isAuthenticated) {
      setSummary(null);
      setHistory([]);
      return;
    }
    setLoading(true);
    try {
      const [sumRes, histRes] = await Promise.all([
        api.getSummary({ period, language }),
        api.getHistory({ category: categoryFilter, search }),
      ]);
      setSummary(sumRes);
      setHistory(histRes.items || []);
    } catch (err) {
      if (err.code === "AUTH_REQUIRED") {
        openLogin(t.authReasonScan);
      }
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [period, categoryFilter, language, isAuthenticated]);

  if (!isAuthenticated) {
    return (
      <div className="mx-auto max-w-xl py-10">
        <div className="eco-card space-y-5 p-8 text-center">
          <span className="mx-auto flex h-14 w-14 items-center justify-center rounded-3xl bg-gradient-to-br from-emerald-500 to-teal-700 text-white shadow-lg shadow-emerald-900/20">
            <Lock className="h-7 w-7" />
          </span>
          <div>
            <h1 className="text-2xl font-extrabold text-emerald-950">
              {t.privateInsightsTitle}
            </h1>
            <p className="mt-2 text-sm leading-relaxed text-slate-600">
              {t.privateInsightsSub}
            </p>
          </div>
          <div className="flex flex-wrap justify-center gap-3 pt-2">
            <button onClick={() => openLogin(t.authReasonScan)} className="eco-btn-primary">
              {t.signIn}
            </button>
            <button onClick={() => openSignup(t.authReasonScan)} className="eco-btn-ghost">
              {t.signUp}
            </button>
          </div>
        </div>
      </div>
    );
  }

  const handleDelete = async (id) => {
    await api.deleteHistoryItem(id).catch(() => {});
    setHistory((prev) => prev.filter((item) => item.id !== id));
    api.getSummary({ period, language }).then(setSummary).catch(() => {});
  };

  const pieData = summary
    ? Object.entries(summary.category_counts || {})
        .filter(([, value]) => value > 0)
        .map(([key, value]) => ({
          name: t[`cat_${key}`] || CATEGORY_STYLES[key]?.label || key,
          value,
          color: CATEGORY_STYLES[key]?.color || "#64748B",
        }))
    : [];

  const hazardCount = summary
    ? (summary.category_counts?.hazardous || 0) + (summary.category_counts?.electronic || 0)
    : 0;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-extrabold tracking-tight text-emerald-950 sm:text-3xl">
            {t.insightsTitle}
          </h1>
          <p className="mt-1 text-sm text-slate-600">{t.insightsSub}</p>
        </div>

        <div className="inline-flex rounded-full border border-emerald-950/10 bg-white p-1 shadow-sm">
          {["daily", "weekly"].map((p) => (
            <button
              key={p}
              onClick={() => setPeriod(p)}
              className={`rounded-full px-4 py-1.5 text-xs font-bold capitalize transition ${
                period === p
                  ? "bg-emerald-700 text-white"
                  : "text-slate-600 hover:text-emerald-900"
              }`}
            >
              {t[p]}
            </button>
          ))}
        </div>
      </div>

      {/* KPI Strip */}
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <KpiCard label={t.kpiTotal} value={summary?.total_items ?? 0} accent="text-slate-900" />
        <KpiCard
          label={t.kpiDiverted}
          value={summary?.diverted_count ?? 0}
          sub={t.kpiDivertedSub}
          accent="text-emerald-700"
        />
        <KpiCard
          label={t.kpiRate}
          value={`${summary?.diversion_rate ?? 0}%`}
          accent="text-sky-700"
        />
        <KpiCard
          label={t.kpiFlagged}
          value={hazardCount}
          sub={t.kpiFlaggedSub}
          accent="text-amber-700"
          icon={AlertTriangle}
        />
      </div>

      {summary?.ai_tip && (
        <div className="eco-card flex items-start gap-3 border border-emerald-200 bg-emerald-50/70 p-4 text-sm text-emerald-950">
          <Sparkles className="mt-0.5 h-5 w-5 shrink-0 text-emerald-600" />
          <p>{summary.ai_tip}</p>
        </div>
      )}

      {/* Charts */}
      <div className="grid gap-4 lg:grid-cols-2">
        <div className="eco-card p-5">
          <h3 className="mb-3 text-sm font-bold text-slate-800">{t.catBreakdown}</h3>
          {pieData.length > 0 ? (
            <>
              <div className="h-52">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie
                      data={pieData}
                      dataKey="value"
                      nameKey="name"
                      innerRadius={56}
                      outerRadius={84}
                      paddingAngle={4}
                    >
                      {pieData.map((entry, idx) => (
                        <Cell key={idx} fill={entry.color} />
                      ))}
                    </Pie>
                    <Tooltip
                      contentStyle={{
                        borderRadius: "14px",
                        border: `1px solid ${isDark ? "#334155" : "#e2e8f0"}`,
                        backgroundColor: isDark ? "#0f172a" : "#ffffff",
                        color: isDark ? "#e2e8f0" : "#0f172a",
                        boxShadow: "0 10px 25px -10px rgba(0,0,0,0.12)",
                      }}
                      itemStyle={{ color: isDark ? "#e2e8f0" : "#0f172a" }}
                    />
                  </PieChart>
                </ResponsiveContainer>
              </div>
              <div className="mt-2 flex flex-wrap justify-center gap-2">
                {pieData.map((d, i) => (
                  <span
                    key={i}
                    className="inline-flex items-center gap-1.5 rounded-full bg-slate-50 px-2.5 py-1 text-[11px] font-semibold text-slate-700 ring-1 ring-slate-200/70"
                  >
                    <span className="h-2 w-2 rounded-full" style={{ backgroundColor: d.color }} />
                    {d.name}: {d.value}
                  </span>
                ))}
              </div>
            </>
          ) : (
            <EmptyState label={t.emptyPie} />
          )}
        </div>

        <div className="eco-card p-5">
          <h3 className="mb-3 text-sm font-bold text-slate-800">{t.activityTrend}</h3>
          {(summary?.timeline || []).length > 0 ? (
            <div className="h-56">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={summary.timeline}>
                  <CartesianGrid strokeDasharray="3 3" stroke={isDark ? "#334155" : "#e2e8f0"} />
                  <XAxis
                    dataKey="date"
                    tick={{ fontSize: 11, fill: isDark ? "#94a3b8" : "#64748b" }}
                    stroke={isDark ? "#475569" : "#cbd5e1"}
                  />
                  <YAxis
                    allowDecimals={false}
                    tick={{ fontSize: 11, fill: isDark ? "#94a3b8" : "#64748b" }}
                    stroke={isDark ? "#475569" : "#cbd5e1"}
                  />
                  <Tooltip
                    contentStyle={{
                      borderRadius: "14px",
                      border: `1px solid ${isDark ? "#334155" : "#e2e8f0"}`,
                      backgroundColor: isDark ? "#0f172a" : "#ffffff",
                      color: isDark ? "#e2e8f0" : "#0f172a",
                    }}
                    labelStyle={{ color: isDark ? "#94a3b8" : "#64748b" }}
                    itemStyle={{ color: isDark ? "#e2e8f0" : "#0f172a" }}
                  />
                  <Area
                    type="monotone"
                    dataKey="count"
                    stroke="#059669"
                    fill="#10b981"
                    fillOpacity={0.2}
                    strokeWidth={2.5}
                  />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <EmptyState label={t.emptyTrend} />
          )}
        </div>
      </div>

      {/* History Filter & List */}
      <div className="eco-card p-5">
        <div className="mb-4 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <h3 className="text-base font-bold text-slate-900">{t.historyTitle}</h3>
          <div className="flex w-full flex-col gap-2 sm:w-auto sm:flex-row">
            <div className="relative flex-1 sm:flex-none">
              <Search className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-400" />
              <input
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                onKeyDown={(e) => e.key === "Enter" && loadData()}
                placeholder={t.searchItems}
                className="eco-input w-full py-1.5 pl-8 text-xs sm:w-44"
              />
            </div>
            <select
              value={categoryFilter}
              onChange={(e) => setCategoryFilter(e.target.value)}
              className="eco-input w-full py-1.5 text-xs sm:w-auto"
            >
              <option value="">{t.allCategories}</option>
              {Object.entries(CATEGORY_STYLES).map(([k, v]) => (
                <option key={k} value={k}>
                  {t[`cat_${k}`] || v.label}
                </option>
              ))}
            </select>
          </div>
        </div>

        {loading ? (
          <div className="flex justify-center py-8 text-emerald-700">
            <Loader2 className="h-5 w-5 animate-spin" />
          </div>
        ) : history.length === 0 ? (
          <EmptyState label={t.emptyHistory} />
        ) : (
          <div className="space-y-2.5">
            {history.map((item) => (
              <div
                key={item.id}
                className="flex flex-col justify-between gap-3 rounded-2xl border border-slate-100 bg-slate-50/70 p-3.5 transition hover:border-emerald-200 sm:flex-row sm:items-center"
              >
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <CategoryBadge category={item.primary_category} />
                    <span className="truncate text-sm font-bold text-slate-900">
                      {item.item_name}
                    </span>
                  </div>
                  <p className="mt-1 line-clamp-1 text-xs text-slate-500">
                    {formatRelativeDate(item.created_at)} • {item.input_type === "image" ? t.photoScan : t.textQuery} • {item.bin_label}
                  </p>
                </div>
                <div className="flex shrink-0 items-center gap-1.5">
                  <button
                    onClick={() => onAskChat?.({ id: item.id, name: item.item_name })}
                    className="eco-btn-ghost py-1.5 text-xs"
                  >
                    <MessageCircle className="h-3.5 w-3.5" /> {t.askBtn}
                  </button>
                  <button
                    onClick={() => handleDelete(item.id)}
                    aria-label="Delete history item"
                    className="rounded-xl p-2 text-slate-400 transition hover:bg-rose-50 hover:text-rose-600"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

function KpiCard({ label, value, sub, accent, icon: Icon }) {
  return (
    <div className="eco-card p-4">
      <div className="flex items-center justify-between">
        <span className="text-[11px] font-bold uppercase tracking-wider text-slate-500">
          {label}
        </span>
        {Icon && <Icon className="h-4 w-4 text-amber-500" />}
      </div>
      <p className={`mt-2 text-2xl font-extrabold sm:text-3xl ${accent}`}>{value}</p>
      {sub && <p className="mt-0.5 text-[11px] text-slate-500">{sub}</p>}
    </div>
  );
}

function EmptyState({ label }) {
  return (
    <div className="flex flex-col items-center justify-center py-10 text-center text-slate-400">
      <Leaf className="mb-2 h-7 w-7 opacity-40" />
      <p className="text-xs">{label}</p>
    </div>
  );
}
