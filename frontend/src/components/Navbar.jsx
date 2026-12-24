import { useEffect, useState } from "react";
import { BarChart3, Camera, Globe, GraduationCap, Leaf, LogOut, User, Wrench } from "lucide-react";
import { api } from "../api/client";
import { useAuth } from "../context/AuthContext";
import { LANGUAGES, useLanguage } from "../context/LanguageContext";

export function Navbar({ activeTab, onChangeTab }) {
  const { language, setLanguage, t } = useLanguage();
  const { user, openLogin, logout } = useAuth();
  const [aiOnline, setAiOnline] = useState(null);

  useEffect(() => {
    api
      .health()
      .then((res) => setAiOnline(Boolean(res?.groq_configured)))
      .catch(() => setAiOnline(false));
  }, []);

  const tabs = [
    { id: "scan", label: t.navScan, icon: Camera },
    { id: "tools", label: t.navTools, icon: Wrench },
    { id: "insights", label: t.navInsights, icon: BarChart3 },
    { id: "learn", label: t.navLearn, icon: GraduationCap },
  ];

  return (
    <>
      <header className="sticky top-0 z-40 px-3 pt-3 sm:px-6">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between gap-2 rounded-full border border-white/90 bg-white/80 px-3 shadow-[0_12px_32px_-14px_rgba(6,78,59,0.2)] backdrop-blur-2xl ring-1 ring-emerald-950/[0.06] sm:px-5">
          {/* Brand + Live AI indicator */}
          <button
            onClick={() => onChangeTab("scan")}
            className="group flex shrink-0 items-center gap-2 text-left"
          >
            <span className="flex h-9 w-9 items-center justify-center rounded-2xl bg-gradient-to-br from-emerald-400 via-emerald-600 to-teal-800 text-white shadow-md shadow-emerald-900/25 ring-1 ring-white/40 transition-transform duration-300 group-hover:rotate-6 group-hover:scale-105 sm:h-10 sm:w-10">
              <Leaf className="h-5 w-5" />
            </span>
            <div className="leading-tight">
              <span className="block text-sm font-extrabold tracking-tight text-emerald-950 sm:text-lg">
                EcoLens <span className="eco-gradient-text">AI</span>
              </span>
              {aiOnline !== null && (
                <span className="hidden items-center gap-1 text-[10px] font-semibold text-slate-500 sm:flex">
                  <span
                    className={`h-1.5 w-1.5 rounded-full ${
                      aiOnline ? "bg-emerald-500 shadow-[0_0_8px_#10b981]" : "bg-amber-400"
                    }`}
                  />
                  {aiOnline ? t.liveAi : t.setupMode}
                </span>
              )}
            </div>
          </button>

          {/* Desktop 4-tab pill bar */}
          <nav
            aria-label="Primary navigation"
            className="hidden items-center gap-1 rounded-full bg-emerald-950/[0.04] p-1 md:flex"
          >
            {tabs.map((tab) => {
              const Icon = tab.icon;
              const active = activeTab === tab.id;
              return (
                <button
                  key={tab.id}
                  onClick={() => onChangeTab(tab.id)}
                  className={`inline-flex items-center gap-1.5 rounded-full px-3.5 py-2 text-sm font-semibold transition-all duration-200 lg:px-4 ${
                    active
                      ? "bg-gradient-to-r from-emerald-600 to-teal-700 text-white shadow-md shadow-emerald-900/20"
                      : "text-slate-600 hover:bg-white/70 hover:text-emerald-900"
                  }`}
                >
                  <Icon className="h-4 w-4" />
                  {tab.label}
                </button>
              );
            })}
          </nav>

          {/* Right Controls: Language + Login/Account */}
          <div className="flex items-center gap-1.5 sm:gap-2">
            <div className="flex items-center gap-1 rounded-full border border-emerald-950/10 bg-white/95 px-2 py-1.5 shadow-sm transition hover:border-emerald-300">
              <Globe className="h-3.5 w-3.5 text-emerald-600" />
              <select
                aria-label="Select language"
                value={language}
                onChange={(e) => setLanguage(e.target.value)}
                className="cursor-pointer bg-transparent pr-0.5 text-xs font-bold text-slate-700 outline-none"
              >
                {LANGUAGES.map((l) => (
                  <option key={l.code} value={l.code}>
                    {l.label} · {l.name}
                  </option>
                ))}
              </select>
            </div>

            {user ? (
              <div className="flex items-center gap-1 rounded-full border border-emerald-200 bg-emerald-50/90 py-1 pl-2 pr-1 shadow-sm">
                <span className="flex h-6 w-6 items-center justify-center rounded-full bg-emerald-700 text-[11px] font-bold text-white uppercase">
                  {(user.name || "U")[0]}
                </span>
                <span className="hidden max-w-[82px] truncate text-xs font-bold text-emerald-950 sm:inline">
                  {user.name.split(" ")[0]}
                </span>
                <button
                  onClick={logout}
                  title={t.logout}
                  aria-label={t.logout}
                  className="rounded-full p-1 text-emerald-800/70 transition hover:bg-white hover:text-rose-600"
                >
                  <LogOut className="h-3.5 w-3.5" />
                </button>
              </div>
            ) : (
              <button
                onClick={() => openLogin()}
                className="inline-flex items-center gap-1.5 rounded-full bg-gradient-to-r from-emerald-700 to-teal-700 px-3.5 py-1.5 text-xs font-bold text-white shadow-sm shadow-emerald-900/20 transition hover:-translate-y-0.5 hover:from-emerald-600 hover:to-teal-600"
              >
                <User className="h-3.5 w-3.5" />
                <span className="hidden sm:inline">{t.signIn}</span>
              </button>
            )}
          </div>
        </div>
      </header>

      {/* Floating Mobile Bottom Nav */}
      <nav
        aria-label="Mobile navigation"
        className="fixed bottom-3 left-3 right-3 z-40 flex items-center justify-around rounded-3xl border border-white/80 bg-white/88 px-2 py-2 shadow-glass backdrop-blur-2xl ring-1 ring-emerald-950/[0.08] md:hidden"
      >
        {tabs.map((tab) => {
          const Icon = tab.icon;
          const active = activeTab === tab.id;
          return (
            <button
              key={tab.id}
              onClick={() => onChangeTab(tab.id)}
              className={`flex flex-col items-center gap-0.5 rounded-2xl px-3 py-1.5 text-[11px] font-bold transition ${
                active
                  ? "bg-gradient-to-br from-emerald-600 to-teal-700 text-white shadow-sm"
                  : "text-slate-500"
              }`}
            >
              <Icon className="h-[18px] w-[18px]" />
              <span>{tab.label}</span>
            </button>
          );
        })}
      </nav>
    </>
  );
}
