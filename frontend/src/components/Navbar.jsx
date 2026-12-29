import { useEffect, useState } from "react";
import { BarChart3, Camera, Globe, GraduationCap, Leaf, Moon, Sun, User, Wrench } from "lucide-react";
import { api } from "../api/client";
import { useAuth } from "../context/AuthContext";
import { useTheme } from "../context/ThemeContext";
import { LANGUAGES, useLanguage } from "../context/LanguageContext";
import { AccountMenu } from "./AccountMenu";

export function Navbar({ activeTab, onChangeTab }) {
  const { language, setLanguage, t } = useLanguage();
  const { user, openLogin } = useAuth();
  const { isDark, toggleTheme } = useTheme();
  const [aiOnline, setAiOnline] = useState(null);

  useEffect(() => {
    let active = true;
    let timer = null;
    const checkHealth = (attempt = 0) => {
      api
        .health()
        .then((res) => {
          if (active) setAiOnline(Boolean(res?.groq_configured));
        })
        .catch(() => {
          if (!active) return;
          setAiOnline(false);
          // Retry gently while Render free-tier wakes up (~30-50s cold start)
          if (attempt < 5) {
            timer = setTimeout(() => checkHealth(attempt + 1), 10000);
          }
        });
    };
    checkHealth();
    return () => {
      active = false;
      if (timer) clearTimeout(timer);
    };
  }, []);

  const tabs = [
    { id: "scan", label: t.navScan, icon: Camera },
    { id: "tools", label: t.navTools, icon: Wrench },
    { id: "insights", label: t.navInsights, icon: BarChart3 },
    { id: "learn", label: t.navLearn, icon: GraduationCap },
  ];

  return (
    <header className="sticky top-0 z-40 px-4 pt-4 sm:px-6">
      <div
        className={`relative mx-auto max-w-6xl rounded-2xl border shadow-[0_14px_38px_-18px_rgba(8,51,68,0.22)] ring-1 ring-cyan-900/[0.05] backdrop-blur-2xl transition-colors duration-300 ${
          isDark
            ? "border-night-700/80 bg-night-900/70 shadow-black/50"
            : "border-slate-200/80 bg-white/85"
        }`}
      >
        {/* Clipped decorative layer (separate so the account menu is never cut off) */}
        <div className="pointer-events-none absolute inset-0 overflow-hidden rounded-2xl">
          <div className="absolute inset-x-0 top-0 h-px">
            <div className="h-full w-1/4 animate-sweep bg-gradient-to-r from-transparent via-cyan-500/70 to-transparent" />
          </div>
          <div className="absolute -left-10 -top-10 h-28 w-28 rounded-full bg-cyan-400/10 blur-2xl" />
          <div className="absolute -bottom-12 right-10 h-24 w-24 rounded-full bg-emerald-400/10 blur-2xl" />
        </div>

        <div className="relative flex h-14 items-center justify-between gap-2 px-3 sm:h-16 sm:px-4">
          {/* Brand */}
          <button
            type="button"
            aria-label="EcoLens AI home"
            onClick={() => onChangeTab("scan")}
            className="group flex shrink-0 items-center gap-2.5 text-left"
          >
            <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-cyan-500 via-teal-500 to-emerald-600 text-white shadow-[0_8px_20px_-8px_rgba(6,182,212,0.8)] ring-1 ring-white/50 transition-transform duration-300 group-hover:scale-105 sm:h-10 sm:w-10">
              <Leaf className="h-5 w-5" />
            </span>
            <div className="leading-tight">
              <span
                className={`block text-sm font-bold tracking-tight sm:text-base ${
                  isDark ? "text-white" : "text-slate-900"
                }`}
              >
                EcoLens{" "}
                <span className="bg-gradient-to-r from-cyan-500 to-emerald-500 bg-clip-text text-transparent">
                  AI
                </span>
              </span>
              {aiOnline !== null && (
                <span
                  className={`hidden items-center gap-1.5 font-mono text-[9px] font-semibold uppercase tracking-[0.16em] sm:flex ${
                    isDark ? "text-night-300" : "text-slate-500"
                  }`}
                >
                  <span
                    className={`h-1.5 w-1.5 rounded-full ${
                      aiOnline
                        ? "animate-pulse bg-emerald-500 shadow-[0_0_8px_#10b981]"
                        : "bg-amber-400"
                    }`}
                  />
                  {aiOnline ? t.liveAi : t.setupMode}
                </span>
              )}
            </div>
          </button>

          {/* Desktop tab bar */}
          <nav
            aria-label="Primary navigation"
            className={`hidden items-center gap-1 rounded-xl border p-1 md:flex ${
              isDark ? "border-night-700/80 bg-night-800/50" : "border-slate-200/80 bg-slate-900/[0.04]"
            }`}
          >
            {tabs.map((tab) => {
              const Icon = tab.icon;
              const active = activeTab === tab.id;
              return (
                <button
                  key={tab.id}
                  type="button"
                  aria-current={active ? "page" : undefined}
                  onClick={() => onChangeTab(tab.id)}
                  className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-sm font-semibold transition-all duration-300 ease-out ${
                    active
                      ? "bg-gradient-to-r from-cyan-600 to-emerald-600 text-white shadow-[0_8px_20px_-8px_rgba(6,182,212,0.8)]"
                      : isDark
                        ? "text-night-200 hover:bg-night-700/70 hover:text-white"
                        : "text-slate-600 hover:bg-white hover:text-slate-900"
                  }`}
                >
                  <Icon className="h-4 w-4" />
                  {tab.label}
                </button>
              );
            })}
          </nav>

          {/* Right controls: theme + language + account */}
          <div className="flex items-center gap-1.5 sm:gap-2">
            <button
              type="button"
              onClick={toggleTheme}
              aria-label={isDark ? "Switch to light mode" : "Switch to dark mode"}
              title={isDark ? "Switch to light mode" : "Switch to dark mode"}
              className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-xl border transition hover:-translate-y-0.5 ${
                isDark
                  ? "border-night-700 bg-night-800/80 text-night-200 hover:border-night-500 hover:text-white"
                  : "border-slate-200/90 bg-white/90 text-slate-600 hover:border-cyan-400 hover:text-cyan-700"
              }`}
            >
              {isDark ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </button>

            <div
              className={`flex min-w-0 items-center gap-1 rounded-xl border px-2 py-1.5 transition hover:border-cyan-400 ${
                isDark ? "border-night-700 bg-night-800/80" : "border-slate-200/90 bg-white/90"
              }`}
            >
              <Globe className={`h-3.5 w-3.5 shrink-0 text-cyan-600`} />
              <select
                aria-label="Select language"
                value={language}
                onChange={(e) => setLanguage(e.target.value)}
                className={`max-w-[86px] cursor-pointer truncate bg-transparent pr-0.5 text-xs font-semibold outline-none sm:max-w-none ${
                  isDark ? "text-night-100" : "text-slate-700"
                }`}
              >
                {LANGUAGES.map((l) => (
                  <option key={l.code} value={l.code} className={isDark ? "bg-night-800 text-night-100" : undefined}>
                    {l.label} · {l.name}
                  </option>
                ))}
              </select>
            </div>

            {user ? (
              <AccountMenu onNavigate={onChangeTab} />
            ) : (
              <button
                type="button"
                onClick={() => openLogin()}
                aria-label={t.signIn}
                className="inline-flex items-center gap-1.5 rounded-xl bg-gradient-to-r from-cyan-600 to-emerald-600 px-3.5 py-2 text-xs font-bold text-white shadow-[0_8px_20px_-8px_rgba(6,182,212,0.8)] transition hover:-translate-y-0.5 hover:shadow-[0_12px_24px_-8px_rgba(6,182,212,0.85)]"
              >
                <User className="h-3.5 w-3.5" />
                <span className="hidden sm:inline">{t.signIn}</span>
              </button>
            )}
          </div>
        </div>

        {/* Mobile tab bar */}
        <nav
          aria-label="Mobile navigation"
          className={`relative grid grid-cols-4 gap-1 border-t px-2 py-2 md:hidden ${
            isDark ? "border-night-700/80" : "border-slate-200/80"
          }`}
        >
          {tabs.map((tab) => {
            const Icon = tab.icon;
            const active = activeTab === tab.id;
            return (
              <button
                key={tab.id}
                type="button"
                aria-current={active ? "page" : undefined}
                onClick={() => onChangeTab(tab.id)}
                className={`flex flex-col items-center justify-center gap-0.5 rounded-lg px-1.5 py-1.5 text-[11px] font-bold transition ${
                  active
                    ? "bg-gradient-to-r from-cyan-600 to-emerald-600 text-white shadow-sm"
                    : isDark
                      ? "text-night-200 hover:bg-night-700/70 hover:text-white"
                      : "text-slate-600 hover:bg-cyan-50 hover:text-cyan-900"
                }`}
              >
                <Icon className="h-4 w-4 shrink-0" />
                <span className="max-w-full truncate">{tab.label}</span>
              </button>
            );
          })}
        </nav>
      </div>
    </header>
  );
}