import { BarChart3, Camera, Globe, GraduationCap, Leaf, Wrench } from "lucide-react";
import { LANGUAGES, useLanguage } from "../context/LanguageContext";

export function Navbar({ activeTab, onChangeTab }) {
  const { language, setLanguage, t } = useLanguage();

  const tabs = [
    { id: "scan", label: t.navScan, icon: Camera },
    { id: "tools", label: t.navTools, icon: Wrench },
    { id: "insights", label: t.navInsights, icon: BarChart3 },
    { id: "learn", label: t.navLearn, icon: GraduationCap },
  ];

  return (
    <>
      <header className="sticky top-0 z-40 border-b border-emerald-950/[0.06] bg-white/75 backdrop-blur-xl">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between gap-3 px-4 sm:px-6">
          {/* Brand */}
          <button
            onClick={() => onChangeTab("scan")}
            className="group flex items-center gap-2.5 text-left"
          >
            <span className="flex h-9 w-9 items-center justify-center rounded-2xl bg-gradient-to-br from-emerald-500 to-emerald-800 text-white shadow-md shadow-emerald-900/20 transition-transform group-hover:scale-105">
              <Leaf className="h-5 w-5" />
            </span>
            <span className="text-base font-extrabold tracking-tight text-emerald-950 sm:text-lg">
              EcoLens <span className="text-emerald-600">AI</span>
            </span>
          </button>

          {/* Desktop 4-tab pill bar */}
          <nav
            aria-label="Primary navigation"
            className="hidden items-center gap-1 rounded-full border border-emerald-950/[0.06] bg-emerald-950/[0.03] p-1 md:flex"
          >
            {tabs.map((tab) => {
              const Icon = tab.icon;
              const active = activeTab === tab.id;
              return (
                <button
                  key={tab.id}
                  onClick={() => onChangeTab(tab.id)}
                  className={`inline-flex items-center gap-2 rounded-full px-4 py-1.5 text-sm font-semibold transition-all duration-200 ${
                    active
                      ? "bg-white text-emerald-900 shadow-sm ring-1 ring-emerald-950/5"
                      : "text-slate-600 hover:text-emerald-800"
                  }`}
                >
                  <Icon className="h-4 w-4" />
                  {tab.label}
                </button>
              );
            })}
          </nav>

          {/* Compact Language Switcher */}
          <div className="flex items-center gap-1 rounded-full border border-slate-200/80 bg-white/90 px-2 py-1 shadow-sm">
            <Globe className="ml-1 hidden h-3.5 w-3.5 text-emerald-600 sm:block" />
            <select
              aria-label="Select language"
              value={language}
              onChange={(e) => setLanguage(e.target.value)}
              className="cursor-pointer bg-transparent pr-1 text-xs font-semibold text-slate-700 outline-none sm:text-sm"
            >
              {LANGUAGES.map((l) => (
                <option key={l.code} value={l.code}>
                  {l.label} · {l.name}
                </option>
              ))}
            </select>
          </div>
        </div>
      </header>

      {/* Clean Mobile Bottom Nav */}
      <nav
        aria-label="Mobile navigation"
        className="fixed bottom-0 left-0 right-0 z-40 flex items-center justify-around border-t border-emerald-950/[0.08] bg-white/90 px-2 py-2 backdrop-blur-xl md:hidden"
      >
        {tabs.map((tab) => {
          const Icon = tab.icon;
          const active = activeTab === tab.id;
          return (
            <button
              key={tab.id}
              onClick={() => onChangeTab(tab.id)}
              className={`flex flex-col items-center gap-0.5 rounded-2xl px-4 py-1.5 text-[11px] font-semibold transition ${
                active ? "bg-emerald-50 text-emerald-800" : "text-slate-500"
              }`}
            >
              <Icon className="h-4.5 w-4.5 h-[18px] w-[18px]" />
              <span>{tab.label}</span>
            </button>
          );
        })}
      </nav>
    </>
  );
}
