import { useEffect, useState } from "react";
import { api } from "./api/client";
import { AuthModal } from "./components/AuthModal";
import { ChatDrawer } from "./components/ChatDrawer";
import { EcoBackdrop } from "./components/EcoBackdrop";
import { ErrorBoundary } from "./components/ErrorBoundary";
import { Navbar } from "./components/Navbar";
import { AuthProvider } from "./context/AuthContext";
import { LanguageProvider, useLanguage } from "./context/LanguageContext";
import { ThemeProvider } from "./context/ThemeContext";
import { InsightsPage } from "./pages/InsightsPage";
import { LearnPage } from "./pages/LearnPage";
import { ScanPage } from "./pages/ScanPage";
import { ToolsPage } from "./pages/ToolsPage";

function AppShell() {
  const { t } = useLanguage();
  const [activeTab, setActiveTab] = useState("scan");
  const [navSeq, setNavSeq] = useState(0);
  const [toolsSub, setToolsSub] = useState("guides");
  const [learnSub, setLearnSub] = useState("poster");
  const [lastResult, setLastResult] = useState(null);
  const [chatOpen, setChatOpen] = useState(false);
  const [linkedItem, setLinkedItem] = useState(null);

  useEffect(() => {
    const pingVisit = () => {
      if (typeof document !== "undefined" && document.visibilityState === "hidden") return;
      api.visit().catch(() => {});
    };
    pingVisit();
    const timer = window.setInterval(pingVisit, 180000);
    return () => window.clearInterval(timer);
  }, []);

  const openChatWithItem = (item) => {
    setLinkedItem(item);
    setChatOpen(true);
  };

  const handleNavigate = (tab, sub) => {
    setActiveTab(tab);
    // Bump the key so tapping the current tab (for example Scan) still resets that page.
    setNavSeq((n) => n + 1);
    if (tab === "tools" && sub) setToolsSub(sub);
    if (tab === "learn" && sub) setLearnSub(sub);
    if (typeof window !== "undefined") window.scrollTo({ top: 0, behavior: "smooth" });
  };

  return (
    <div className="relative min-h-screen flex flex-col overflow-x-clip">
      <EcoBackdrop />

      <Navbar activeTab={activeTab} onChangeTab={handleNavigate} />

      <main className="mx-auto w-full max-w-6xl flex-1 px-4 pb-24 pt-6 sm:px-6 md:pb-16 md:pt-8">
        <div key={`${activeTab}-${navSeq}`} className="page-transition">
          <ErrorBoundary>
          {activeTab === "scan" && (
            <ScanPage
              lastResult={lastResult}
              onResultChange={setLastResult}
              onAskChat={openChatWithItem}
              onNavigate={handleNavigate}
            />
          )}
          {activeTab === "tools" && <ToolsPage initialSub={toolsSub} />}
          {activeTab === "insights" && <InsightsPage onAskChat={openChatWithItem} />}
          {activeTab === "learn" && <LearnPage initialSub={learnSub} />}
          </ErrorBoundary>
        </div>
      </main>

      <footer className="hidden border-t border-cyan-900/10 py-5 text-center font-mono text-[11px] tracking-wide text-slate-500 md:block">
        {t.footer}
      </footer>

      <ChatDrawer
        open={chatOpen}
        onToggle={() => setChatOpen((prev) => !prev)}
        linkedItem={linkedItem}
        onClearLinked={() => setLinkedItem(null)}
      />

      <AuthModal />
    </div>
  );
}

export default function App() {
  return (
    <ThemeProvider>
      <LanguageProvider>
        <AuthProvider>
          <AppShell />
        </AuthProvider>
      </LanguageProvider>
    </ThemeProvider>
  );
}