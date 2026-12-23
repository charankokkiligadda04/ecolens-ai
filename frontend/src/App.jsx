import { useState } from "react";
import { ChatDrawer } from "./components/ChatDrawer";
import { Navbar } from "./components/Navbar";
import { LanguageProvider } from "./context/LanguageContext";
import { InsightsPage } from "./pages/InsightsPage";
import { LearnPage } from "./pages/LearnPage";
import { ScanPage } from "./pages/ScanPage";
import { ToolsPage } from "./pages/ToolsPage";

function AppShell() {
  const [activeTab, setActiveTab] = useState("scan");
  const [lastResult, setLastResult] = useState(null);
  const [chatOpen, setChatOpen] = useState(false);
  const [linkedItem, setLinkedItem] = useState(null);

  const openChatWithItem = (item) => {
    setLinkedItem(item);
    setChatOpen(true);
  };

  return (
    <div className="relative min-h-screen flex flex-col overflow-x-clip">
      {/* Subtle fixed botanical environment backdrop (zero interference with UI/contrast) */}
      <div
        aria-hidden="true"
        className="pointer-events-none fixed inset-0 -z-10"
      >
        <img
          src="/images/hero-eco-bg.jpg"
          alt=""
          className="h-full w-full object-cover object-center opacity-[0.68]"
        />
        <div className="absolute inset-0 bg-gradient-to-b from-[#f3f8f5]/45 via-[#f3f8f5]/35 to-[#f3f8f5]/85" />
      </div>

      <Navbar activeTab={activeTab} onChangeTab={setActiveTab} />

      <main className="mx-auto w-full max-w-6xl flex-1 px-4 pb-28 pt-8 sm:px-6 md:pb-16">
        {activeTab === "scan" && (
          <ScanPage
            lastResult={lastResult}
            onResultChange={setLastResult}
            onAskChat={openChatWithItem}
          />
        )}
        {activeTab === "tools" && <ToolsPage />}
        {activeTab === "insights" && <InsightsPage onAskChat={openChatWithItem} />}
        {activeTab === "learn" && <LearnPage />}
      </main>

      <footer className="hidden border-t border-emerald-950/[0.06] py-5 text-center text-xs text-slate-400 md:block">
        EcoLens AI • Computer Vision + RAG (FAISS) + Groq Cloud + Multilingual Voice
      </footer>

      <ChatDrawer
        open={chatOpen}
        onToggle={() => setChatOpen((prev) => !prev)}
        linkedItem={linkedItem}
        onClearLinked={() => setLinkedItem(null)}
      />
    </div>
  );
}

export default function App() {
  return (
    <LanguageProvider>
      <AppShell />
    </LanguageProvider>
  );
}
