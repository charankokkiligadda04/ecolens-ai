import { useEffect, useRef, useState } from "react";
import {
  ArrowLeft,
  BarChart3,
  BookOpen,
  ChevronDown,
  KeyRound,
  Leaf,
  Loader2,
  LogOut,
  ScanLine,
  ShieldCheck,
  Sparkles,
  Wrench,
} from "lucide-react";
import { api } from "../api/client";
import { useAuth } from "../context/AuthContext";
import { useLanguage } from "../context/LanguageContext";

/**
 * Account section that opens when the user clicks their username.
 * Shows profile info, private stats, quick links and a password change form.
 */
export function AccountMenu({ onNavigate }) {
  const { user, logout } = useAuth();
  const { language, t } = useLanguage();
  const [open, setOpen] = useState(false);
  const [view, setView] = useState("menu"); // "menu" | "password"
  const [stats, setStats] = useState(null);
  const [currentPw, setCurrentPw] = useState("");
  const [newPw, setNewPw] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [done, setDone] = useState(false);
  const wrapRef = useRef(null);

  useEffect(() => {
    if (!open) return undefined;
    const onDocClick = (e) => {
      if (wrapRef.current && !wrapRef.current.contains(e.target)) setOpen(false);
    };
    const onKey = (e) => {
      if (e.key === "Escape") setOpen(false);
    };
    document.addEventListener("mousedown", onDocClick);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onDocClick);
      document.removeEventListener("keydown", onKey);
    };
  }, [open]);

  useEffect(() => {
    if (!open) return;
    let active = true;
    api
      .getSummary({ period: "weekly", language })
      .then((res) => {
        if (active) setStats(res);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [open, language]);

  useEffect(() => {
    setOpen(false);
    setView("menu");
  }, [user?.id]);

  if (!user) return null;

  const initial = (user.name || "U").trim().charAt(0).toUpperCase();
  const firstName = (user.name || "").split(" ")[0] || "User";

  const toggle = () => {
    setOpen((v) => !v);
    setView("menu");
    setError("");
    setDone(false);
  };

  const go = (tab) => {
    setOpen(false);
    onNavigate(tab);
  };

  const submitPassword = async (e) => {
    e.preventDefault();
    setError("");
    setDone(false);
    if (newPw.length < 6) {
      setError(t.passwordTooShort || "New password must have at least 6 characters.");
      return;
    }
    setSaving(true);
    try {
      await api.changePassword({ current_password: currentPw, new_password: newPw });
      setCurrentPw("");
      setNewPw("");
      setDone(true);
    } catch (err) {
      setError(err?.message || t.errGeneric);
    } finally {
      setSaving(false);
    }
  };

  const items = [
    { id: "scan", icon: ScanLine, label: t.navScan },
    { id: "insights", icon: BarChart3, label: t.navInsights },
    { id: "tools", icon: Wrench, label: t.navTools },
    { id: "learn", icon: BookOpen, label: t.navLearn },
  ];

  return (
    <div ref={wrapRef} className="relative">
      <button
        type="button"
        onClick={toggle}
        aria-haspopup="menu"
        aria-expanded={open}
        aria-label={t.accountMenu || "Open account menu"}
        className={`flex items-center gap-1.5 rounded-xl border px-2 py-1.5 transition ${
          open
            ? "border-cyan-500 bg-cyan-50 text-slate-900 shadow-[0_0_0_3px_rgba(6,182,212,0.15)]"
            : "border-slate-200/90 bg-white/90 text-slate-700 hover:border-cyan-400 hover:bg-cyan-50/60"
        }`}
      >
        <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-gradient-to-br from-cyan-500 to-emerald-600 text-xs font-bold text-white uppercase">
          {initial}
        </span>
        <span className="hidden max-w-[92px] truncate text-xs font-semibold sm:inline">
          {firstName}
        </span>
        <ChevronDown
          className={`h-3.5 w-3.5 text-cyan-600 transition-transform duration-200 ${
            open ? "rotate-180" : ""
          }`}
        />
      </button>

      {open && (
        <div
          role="menu"
          aria-label={t.accountMenu || "Account menu"}
          className="absolute right-0 top-[calc(100%+12px)] z-50 w-[292px] origin-top-right animate-menu-in overflow-hidden rounded-2xl border border-slate-200/90 bg-white/95 text-slate-800 shadow-[0_24px_60px_-18px_rgba(8,51,68,0.35)] ring-1 ring-cyan-900/[0.05] backdrop-blur-2xl"
        >
          <div className="h-px w-full bg-gradient-to-r from-transparent via-cyan-500/70 to-transparent" />

          {/* Profile block */}
          <div className="flex items-center gap-3 px-4 py-4">
            <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-cyan-500 via-teal-500 to-emerald-600 text-base font-bold text-white shadow-[0_8px_20px_-8px_rgba(6,182,212,0.8)]">
              {initial}
            </span>
            <div className="min-w-0">
              <p className="truncate text-sm font-bold text-slate-900">{user.name}</p>
              <p className="truncate font-mono text-[11px] text-slate-500">{user.email}</p>
              <p className="mt-1 inline-flex items-center gap-1 rounded-md bg-emerald-50 px-1.5 py-0.5 font-mono text-[9px] font-semibold uppercase tracking-[0.14em] text-emerald-700 ring-1 ring-emerald-200">
                <ShieldCheck className="h-2.5 w-2.5" />
                {t.accountPrivate || "Private account"}
              </p>
            </div>
          </div>

          {view === "password" ? (
            <form onSubmit={submitPassword} className="px-4 pb-4">
              <button
                type="button"
                onClick={() => {
                  setView("menu");
                  setError("");
                  setDone(false);
                }}
                className="mb-3 inline-flex items-center gap-1.5 text-xs font-semibold text-cyan-700 transition hover:text-cyan-800"
              >
                <ArrowLeft className="h-3.5 w-3.5" />
                {t.back || "Back"}
              </button>

              <label className="mb-1 block font-mono text-[10px] uppercase tracking-[0.14em] text-slate-500">
                {t.currentPassword || "Current password"}
              </label>
              <input
                type="password"
                autoComplete="current-password"
                value={currentPw}
                onChange={(e) => setCurrentPw(e.target.value)}
                required
                className="mb-3 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-800 outline-none placeholder:text-slate-400 focus:border-cyan-500 focus:ring-2 focus:ring-cyan-500/15"
              />

              <label className="mb-1 block font-mono text-[10px] uppercase tracking-[0.14em] text-slate-500">
                {t.newPassword || "New password"}
              </label>
              <input
                type="password"
                autoComplete="new-password"
                value={newPw}
                onChange={(e) => setNewPw(e.target.value)}
                required
                minLength={6}
                placeholder={t.passwordPlaceholder}
                className="mb-3 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-800 outline-none placeholder:text-slate-400 focus:border-cyan-500 focus:ring-2 focus:ring-cyan-500/15"
              />

              {error && (
                <p className="mb-2 rounded-lg border border-rose-200 bg-rose-50 px-2.5 py-1.5 text-xs font-medium text-rose-700">
                  {error}
                </p>
              )}
              {done && (
                <p className="mb-2 rounded-lg border border-emerald-200 bg-emerald-50 px-2.5 py-1.5 text-xs font-medium text-emerald-700">
                  {t.passwordChanged || "Password updated."}
                </p>
              )}

              <button
                type="submit"
                disabled={saving}
                className="inline-flex w-full items-center justify-center gap-2 rounded-lg bg-gradient-to-r from-cyan-600 to-emerald-600 px-3 py-2 text-sm font-bold text-white transition hover:brightness-110 disabled:opacity-60"
              >
                {saving ? <Loader2 className="h-4 w-4 animate-spin" /> : <KeyRound className="h-4 w-4" />}
                {t.savePassword || "Save password"}
              </button>
            </form>
          ) : (
            <>
              {/* Weekly stats strip */}
              <div className="mx-4 mb-3 grid grid-cols-2 gap-2">
                <div className="rounded-xl border border-slate-200 bg-slate-50/80 px-3 py-2">
                  <p className="font-mono text-[9px] uppercase tracking-[0.14em] text-slate-500">
                    {t.accountScans || "7-day scans"}
                  </p>
                  <p className="mt-0.5 text-lg font-bold text-cyan-700">
                    {stats?.total_items ?? "–"}
                  </p>
                </div>
                <div className="rounded-xl border border-slate-200 bg-slate-50/80 px-3 py-2">
                  <p className="font-mono text-[9px] uppercase tracking-[0.14em] text-slate-500">
                    {t.accountDiversion || "Diverted"}
                  </p>
                  <p className="mt-0.5 text-lg font-bold text-emerald-700">
                    {stats ? `${stats.diversion_rate ?? 0}%` : "–"}
                  </p>
                </div>
              </div>

              {/* Quick links */}
              <div className="px-2 pb-2">
                <p className="px-2 pb-1 font-mono text-[9px] font-semibold uppercase tracking-[0.16em] text-slate-400">
                  {t.accountShortcuts || "Shortcuts"}
                </p>
                {items.map(({ id, icon: Icon, label }) => (
                  <button
                    key={id}
                    type="button"
                    role="menuitem"
                    onClick={() => go(id)}
                    className="flex w-full items-center gap-2.5 rounded-lg px-2.5 py-2 text-left text-sm font-medium text-slate-700 transition hover:bg-cyan-50 hover:text-cyan-900"
                  >
                    <Icon className="h-4 w-4 text-cyan-600" />
                    {label}
                  </button>
                ))}
                <button
                  type="button"
                  role="menuitem"
                  onClick={() => {
                    setView("password");
                    setError("");
                    setDone(false);
                  }}
                  className="flex w-full items-center gap-2.5 rounded-lg px-2.5 py-2 text-left text-sm font-medium text-slate-700 transition hover:bg-cyan-50 hover:text-cyan-900"
                >
                  <KeyRound className="h-4 w-4 text-cyan-600" />
                  {t.changePassword || "Change password"}
                </button>
              </div>

              {/* Sign out */}
              <div className="border-t border-slate-200 p-2">
                <button
                  type="button"
                  role="menuitem"
                  onClick={() => {
                    setOpen(false);
                    logout();
                  }}
                  className="flex w-full items-center gap-2.5 rounded-lg px-2.5 py-2 text-left text-sm font-semibold text-rose-600 transition hover:bg-rose-50 hover:text-rose-700"
                >
                  <LogOut className="h-4 w-4" />
                  {t.logout}
                </button>
              </div>
            </>
          )}

          <div className="flex items-center justify-between border-t border-slate-200 bg-slate-50/80 px-4 py-2 font-mono text-[9px] uppercase tracking-[0.14em] text-slate-400">
            <span className="inline-flex items-center gap-1">
              <Leaf className="h-2.5 w-2.5 text-emerald-600" />
              EcoLens AI
            </span>
            <span className="inline-flex items-center gap-1 text-cyan-700">
              <Sparkles className="h-2.5 w-2.5" />
              v2.0
            </span>
          </div>
        </div>
      )}
    </div>
  );
}
