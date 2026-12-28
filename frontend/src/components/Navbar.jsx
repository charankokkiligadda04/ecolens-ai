import { useEffect, useState } from "react";
import { BarChart3, Camera, Globe, GraduationCap, Leaf, User, Wrench } from "lucide-react";
import { api } from "../api/client";
import { useAuth } from "../context/AuthContext";
import { LANGUAGES, useLanguage } from "../context/LanguageContext";
import { AccountMenu } from "./AccountMenu";

export function Navbar({ activeTab, onChangeTab }) {
  const { language, setLanguage, t } = useLanguage();
  const { user, openLogin } = useAuth();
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
    <header className="sticky top-0 z-40 px-3 pt-3 sm:px-6">
      <div className="relative mx-auto max-w-6xl rounded-2xl border border-cyan-400/20 bg-slate-950/[0.94] shadow-console backdrop-blur-2xl">
        {/* Clipped decorative layer (kept separate so the account menu is never cut off) */}
        <div className="pointer-events-none absolute inset-0 overflow-hidden rounded-2xl">
          <div className="absolute inset-x-0 top-0 h-px">
            <div className="h-full w-1/4 animate-sweep bg-gradient-to-r from-transparent via-cyan-400 to-transparent" />
          </div>
          <div className="absolute -left-10 -top-10 h-32 w-32 rounded-full bg-cyan-500/20 blur-2xl" />
          <div className="absolute -bottom-12 right-10 h-28 w-28 rounded-full bg-emerald-500/15 blur-2xl" />
        </div>

        <div className="relative flex h-14 items-center justify-between gap-2 px-3 sm:h-16 sm:px-4">
          {/* Brand */}
          <button
            onClick={() => onChangeTab("scan")}
            className="group flex shrink-0 items-center gap-2.5 text-left"
          >
            <span className="relative flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-cyan-400 via-teal-400 to-emerald-500 text-slate-950 shadow-[0_0_20px_-4px_rgba(34,211,238,0.75)] ring-1 ring-white/30 transition-transform duration-300 group-hover:scale-105 sm:h-10 sm:w-10">
              <Leaf className="h-5 w-5" />
            </span>
            <div className="leading-tight">
              <span className="block text-sm font-bold tracking-tight text-white sm:text-base">
                EcoLens <span className="bg-gradient-to-r from-cyan-300 to-emerald-300 bg-clip-text text-transparent">AI</span>
              </span>
              {aiOnline !== null && (
                <span className="hidden items-center gap-1.5 font-mono text-[9px] font-semibold uppercase tracking-[0.16em] text-slate-400 sm:flex">
                  <span
                    className={`h-1.5 w-1.5 rounded-full ${
                      aiOnline
                        ? "animate-pulse bg-emerald-400 shadow-[0_0_8px_#34d399]"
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
            className="hidden items-center gap-1 rounded-xl border border-white/10 bg-white/[0.04] p-1 md:flex"
          >
            {tabs.map((tab) => {
              const Icon = tab.icon;
              const active = activeTab === tab.id;
              return (
                <button
                  key={tab.id}
                  onClick={() => onChangeTab(tab.id)}
                  className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-sm font-semibold transition-all duration-300 ease-out ${
                    active
                      ? "bg-gradient-to-r from-cyan-500 to-emerald-500 text-slate-950 shadow-[0_0_20px_-6px_rgba(34,211,238,0.9)]"
                      : "text-slate-300 hover:bg-white/10 hover:text-white"
                  }`}
                >
                  <Icon className="h-4 w-4" />
                  {tab.label}
                </button>
              );
            })}
          </nav>

          {/* Right controls: language + account */}
          <div className="flex items-center gap-1.5 sm:gap-2">
            <div className="flex min-w-0 items-center gap-1 rounded-xl border border-white/15 bg-white/5 px-2 py-1.5 transition hover:border-cyan-400/50">
              <Globe className="h-3.5 w-3.5 shrink-0 text-cyan-300" />
              <select
                aria-label="Select language"
                value={language}
                onChange={(e) => setLanguage(e.target.value)}
                className="max-w-[86px] cursor-pointer truncate bg-transparent pr-0.5 text-xs font-semibold text-slate-100 outline-none sm:max-w-none"
              >
                {LANGUAGES.map((l) => (
                  <option key={l.code} value={l.code} className="bg-slate-900 text-slate-100">
                    {l.label} · {l.name}
                  </option>
                ))}
              </select>
            </div>

            {user ? (
              <AccountMenu onNavigate={onChangeTab} />
            ) : (
              <button
                onClick={() => openLogin()}
                className="inline-flex items-center gap-1.5 rounded-xl bg-gradient-to-r from-cyan-400 to-emerald-400 px-3.5 py-2 text-xs font-bold text-slate-950 shadow-[0_0_18px_-6px_rgba(34,211,238,0.9)] transition hover:-translate-y-0.5 hover:shadow-[0_0_24px_-4px_rgba(34,211,238,0.9)]"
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
          className="relative grid grid-cols-4 gap-1 border-t border-white/10 px-2 py-2 md:hidden"
        >
          {tabs.map((tab) => {
            const Icon = tab.icon;
            const active = activeTab === tab.id;
            return (
              <button
                key={tab.id}
                onClick={() => onChangeTab(tab.id)}
                className={`flex flex-col items-center justify-center gap-0.5 rounded-lg px-1.5 py-1.5 text-[11px] font-bold transition ${
                  active
                    ? "bg-gradient-to-r from-cyan-500 to-emerald-500 text-slate-950 shadow-sm"
                    : "text-slate-300 hover:bg-white/10 hover:text-white"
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
