import { useEffect, useRef, useState } from "react";
import {
  BookOpen,
  ExternalLink,
  Loader2,
  Lock,
  MessageCircle,
  Mic,
  Plus,
  Send,
  Square,
  Trash2,
  Volume2,
  VolumeX,
  X,
} from "lucide-react";
import { api } from "../api/client";
import { useAuth } from "../context/AuthContext";
import { LANGUAGES, useLanguage } from "../context/LanguageContext";

function extractDomain(url = "") {
  try {
    return new URL(url).hostname.replace(/^www\./, "");
  } catch {
    return "Source";
  }
}

function renderInlineRich(text, keyPrefix = "") {
  // Matches markdown links [label](https://...), bare URLs https://..., or **bold**
  const pattern = /(\[[^\]]+\]\(https?:\/\/[^\s)]+\)|https?:\/\/[^\s|<>)\]]+|\*\*[^*]+\*\*)/g;
  const parts = String(text || "").split(pattern);
  return parts.map((part, i) => {
    if (!part) return null;
    const mdLink = part.match(/^\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)$/);
    if (mdLink) {
      return (
        <a
          key={`${keyPrefix}-l-${i}`}
          href={mdLink[2]}
          target="_blank"
          rel="noopener noreferrer"
          className="inline-flex max-w-full items-center gap-1 rounded-lg bg-emerald-50 px-1.5 py-0.5 text-xs font-semibold text-emerald-700 underline decoration-emerald-300 underline-offset-2 transition hover:bg-emerald-100 hover:text-emerald-900 break-words"
        >
          <span className="break-words">{mdLink[1]}</span>
          <ExternalLink className="h-3 w-3 shrink-0" />
        </a>
      );
    }
    if (/^https?:\/\//.test(part)) {
      const cleanUrl = part.replace(/[.,;:!?]+$/, "");
      const trailing = part.slice(cleanUrl.length);
      return (
        <span key={`${keyPrefix}-u-${i}`}>
          <a
            href={cleanUrl}
            target="_blank"
            rel="noopener noreferrer"
            className="mt-0.5 inline-flex max-w-full items-center gap-1 rounded-full border border-emerald-200 bg-emerald-50 px-2.5 py-0.5 text-[11px] font-bold text-emerald-800 transition hover:border-emerald-400 hover:bg-emerald-100"
            title={cleanUrl}
          >
            <ExternalLink className="h-3 w-3 shrink-0 text-emerald-600" />
            <span className="truncate">{extractDomain(cleanUrl)}</span>
          </a>
          {trailing}
        </span>
      );
    }
    if (part.startsWith("**") && part.endsWith("**") && part.length > 4) {
      return (
        <strong key={`${keyPrefix}-b-${i}`} className="font-bold text-slate-900">
          {part.slice(2, -2)}
        </strong>
      );
    }
    return <span key={`${keyPrefix}-t-${i}`}>{part}</span>;
  });
}

function RichChatContent({ text }) {
  const lines = String(text || "").split(/\r?\n/);
  const blocks = [];

  for (let i = 0; i < lines.length; i++) {
    const raw = lines[i];
    const trimmed = raw.trim();
    if (!trimmed) {
      blocks.push(<div key={`sp-${i}`} className="h-1.5" />);
      continue;
    }

    // Skip markdown table divider rows like |---|---|---|
    if (/^\|?[\s:-]+\|[\s|:-]+\|?$/.test(trimmed)) {
      continue;
    }

    // Convert markdown pipe table rows (| Title | Desc | https://... |) into neat stacked source cards
    if (trimmed.includes("|") && trimmed.split("|").filter((c) => c.trim()).length >= 2) {
      const cells = trimmed
        .split("|")
        .map((c) => c.trim())
        .filter(Boolean);
      const joinedHeader = cells.join(" ").toLowerCase();
      // Skip obvious table header labels
      if (
        (joinedHeader.includes("source") || joinedHeader.includes("organization")) &&
        (joinedHeader.includes("url") || joinedHeader.includes("link") || joinedHeader.includes("description")) &&
        !trimmed.includes("http")
      ) {
        continue;
      }
      const urlCell = cells.find((c) => /https?:\/\/[^\s]+/.test(c));
      const urlMatch = urlCell ? urlCell.match(/https?:\/\/[^\s|<>)\]]+/) : null;
      const cleanUrl = urlMatch ? urlMatch[0].replace(/[.,;:!?)]+$/, "") : null;
      const textCells = cells
        .filter((c) => c !== urlCell)
        .map((c) => c.replace(/\*\*/g, "").trim())
        .filter(Boolean);

      if (cleanUrl || textCells.length > 0) {
        blocks.push(
          <div
            key={`row-${i}`}
            className="my-1.5 rounded-xl border border-emerald-950/10 bg-slate-50/90 p-2.5 text-xs transition hover:border-emerald-300"
          >
            {textCells[0] && (
              <p className="font-bold text-slate-900 leading-snug">{textCells[0]}</p>
            )}
            {textCells.slice(1).map((tc, tIdx) => (
              <p key={tIdx} className="mt-0.5 text-[11px] leading-relaxed text-slate-600">
                {tc}
              </p>
            ))}
            {cleanUrl && (
              <a
                href={cleanUrl}
                target="_blank"
                rel="noopener noreferrer"
                className="mt-2 inline-flex items-center gap-1 rounded-full bg-emerald-700 px-2.5 py-1 text-[11px] font-bold text-white shadow-sm transition hover:bg-emerald-600"
              >
                <ExternalLink className="h-3 w-3 shrink-0" />
                <span>{extractDomain(cleanUrl)}</span>
              </a>
            )}
          </div>
        );
        continue;
      }
    }

    // Strip markdown heading hashes into crisp bold labels
    const heading = trimmed.match(/^#{1,4}\s+(.*)$/);
    if (heading) {
      blocks.push(
        <p key={`h-${i}`} className="pt-1 text-xs font-extrabold uppercase tracking-wide text-emerald-900">
          {renderInlineRich(heading[1], `h-${i}`)}
        </p>
      );
      continue;
    }

    blocks.push(
      <p key={`p-${i}`} className="break-words [overflow-wrap:anywhere] leading-relaxed">
        {renderInlineRich(trimmed, `p-${i}`)}
      </p>
    );
  }

  return <div className="space-y-1 overflow-hidden">{blocks}</div>;
}

export function ChatDrawer({ open, onToggle, linkedItem, onClearLinked }) {
  const { language, langObj, t } = useLanguage();
  const { isAuthenticated, openLogin, openSignup, requireAuth } = useAuth();
  const [sessions, setSessions] = useState([]);
  const [sessionId, setSessionId] = useState(null);
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState(null);

  // Voice STT state
  const [recording, setRecording] = useState(false);
  const [transcribing, setTranscribing] = useState(false);
  const mediaRecorderRef = useRef(null);
  const chunksRef = useRef([]);
  const recognitionRef = useRef(null);

  // Voice TTS state
  const [speakingIdx, setSpeakingIdx] = useState(null);
  const audioRef = useRef(null);
  const endRef = useRef(null);

  useEffect(() => {
    if (open && isAuthenticated) {
      api
        .listChatSessions()
        .then((res) => setSessions(res.sessions || []))
        .catch(() => {});
    } else if (!isAuthenticated) {
      setSessions([]);
      setSessionId(null);
      setMessages([]);
    }
  }, [open, isAuthenticated]);

  useEffect(() => {
    endRef.current?.scrollIntoView?.({ behavior: "smooth" });
  }, [messages, sending]);

  useEffect(() => {
    return () => {
      stopSpeaking();
      mediaRecorderRef.current?.stream?.getTracks?.().forEach((tr) => tr.stop());
    };
  }, []);

  const stopSpeaking = () => {
    if (typeof window !== "undefined" && window.speechSynthesis) {
      window.speechSynthesis.cancel();
    }
    if (audioRef.current) {
      audioRef.current.pause();
      audioRef.current = null;
    }
    setSpeakingIdx(null);
  };

  const speakMessage = async (text, idx) => {
    if (speakingIdx === idx) {
      stopSpeaking();
      return;
    }
    stopSpeaking();
    setSpeakingIdx(idx);

    const bcp47 = langObj.bcp47 || "en-IN";
    const synth = typeof window !== "undefined" ? window.speechSynthesis : null;
    const voices = synth ? synth.getVoices() : [];
    const matchingVoice = voices.find((v) =>
      v.lang.toLowerCase().startsWith(language.toLowerCase())
    );

    // Primary: zero-cost instant browser SpeechSynthesis when regional voice is installed
    if (synth && (matchingVoice || language === "en")) {
      const utter = new SpeechSynthesisUtterance(text.replace(/[*_#`]+/g, " "));
      utter.lang = bcp47;
      if (matchingVoice) utter.voice = matchingVoice;
      utter.onend = () => setSpeakingIdx(null);
      utter.onerror = () => setSpeakingIdx(null);
      synth.speak(utter);
      return;
    }

    // Automatic fallback: backend gTTS MP3 stream for Telugu/Hindi/Tamil/Kannada
    try {
      const blob = await api.speakVoiceBlob({ text, language });
      const url = URL.createObjectURL(blob);
      const audio = new Audio(url);
      audioRef.current = audio;
      audio.onended = () => {
        URL.revokeObjectURL(url);
        setSpeakingIdx(null);
      };
      audio.onerror = () => {
        URL.revokeObjectURL(url);
        setSpeakingIdx(null);
      };
      await audio.play();
    } catch {
      setSpeakingIdx(null);
    }
  };

  const sendMessage = async (textToSend, inputMode = "text") => {
    if (!requireAuth(t.authReasonChat)) return;
    const clean = (textToSend ?? input).trim();
    if (!clean || sending) return;
    setError(null);
    setInput("");
    setMessages((prev) => [...prev, { role: "user", content: clean, input_mode: inputMode }]);
    setSending(true);
    try {
      const res = await api.sendChat({
        message: clean,
        session_id: sessionId,
        language,
        classification_id: linkedItem?.id || null,
        input_mode: inputMode,
      });
      setSessionId(res.session_id);
      setMessages((prev) => [
        ...prev,
        { role: "assistant", content: res.reply, rag_sources: res.rag_sources || [] },
      ]);
      api
        .listChatSessions()
        .then((s) => setSessions(s.sessions || []))
        .catch(() => {});
    } catch (err) {
      if (err.code === "AUTH_REQUIRED") {
        requireAuth(t.authReasonChat);
      } else {
        setError(err.message);
      }
    } finally {
      setSending(false);
    }
  };

  const startVoiceRecording = async () => {
    if (!requireAuth(t.authReasonChat)) return;
    setError(null);
    if (recording) {
      stopVoiceRecording();
      return;
    }

    // Primary: MediaRecorder -> Groq Whisper STT (works in ALL browsers & Telugu/Hindi/English!)
    if (navigator.mediaDevices?.getUserMedia && typeof MediaRecorder !== "undefined") {
      try {
        const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
        chunksRef.current = [];
        const recorder = new MediaRecorder(stream);
        mediaRecorderRef.current = recorder;

        recorder.ondataavailable = (e) => {
          if (e.data && e.data.size > 0) chunksRef.current.push(e.data);
        };
        recorder.onstop = async () => {
          stream.getTracks().forEach((tr) => tr.stop());
          const mime = recorder.mimeType || "audio/webm";
          const blob = new Blob(chunksRef.current, { type: mime });
          if (blob.size < 200) return;
          setTranscribing(true);
          try {
            const res = await api.transcribeVoice({
              blob,
              filename: mime.includes("mp4") ? "voice.mp4" : "voice.webm",
              language,
            });
            if (res.text) {
              await sendMessage(res.text, "voice");
            } else {
              setError("Could not hear speech clearly. Please try again.");
            }
          } catch (err) {
            setError(err.message);
          } finally {
            setTranscribing(false);
          }
        };

        recorder.start();
        setRecording(true);
        return;
      } catch {
        // Fall through to Web Speech API or friendly error
      }
    }

    // Fallback: browser Web Speech API
    const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (SpeechRec) {
      const rec = new SpeechRec();
      rec.lang = langObj.bcp47 || "en-IN";
      rec.interimResults = false;
      recognitionRef.current = rec;
      rec.onresult = (e) => {
        const transcript = e.results?.[0]?.[0]?.transcript;
        if (transcript) sendMessage(transcript, "voice");
      };
      rec.onerror = () => {
        setRecording(false);
        setError("Microphone access denied or speech not recognized.");
      };
      rec.onend = () => setRecording(false);
      rec.start();
      setRecording(true);
    } else {
      setError("Microphone recording is not supported in this browser.");
    }
  };

  const stopVoiceRecording = () => {
    setRecording(false);
    if (mediaRecorderRef.current && mediaRecorderRef.current.state !== "inactive") {
      mediaRecorderRef.current.stop();
    }
    if (recognitionRef.current) {
      recognitionRef.current.stop();
      recognitionRef.current = null;
    }
  };

  const loadSession = async (id) => {
    try {
      const res = await api.getChatSession(id);
      setSessionId(res.id);
      setMessages(res.messages || []);
      setError(null);
    } catch (err) {
      setError(err.message);
    }
  };

  const startNewChat = () => {
    stopSpeaking();
    setSessionId(null);
    setMessages([]);
    setError(null);
  };

  const deleteSession = async (id, e) => {
    e.stopPropagation();
    try {
      await api.deleteChatSession(id);
      setSessions((prev) => prev.filter((s) => s.id !== id));
      if (sessionId === id) startNewChat();
    } catch {
      // ignore
    }
  };

  const sourceLabel = (src) => {
    const path = String(src?.source || "").toLowerCase();
    if (path.includes("plastic")) return t.guide_plastic_title;
    if (path.includes("paper")) return t.guide_paper_title;
    if (path.includes("metal")) return t.guide_metal_title;
    if (path.includes("glass")) return t.guide_glass_title;
    if (path.includes("organic")) return t.guide_organic_title;
    if (path.includes("ewaste") || path.includes("hazardous")) return t.guide_electronic_title;
    if (path.includes("compost")) return t.subCompost;
    if (path.includes("reuse")) return t.subReuse;
    if (path.includes("categories")) return t.trustRag;
    return src?.section || t.subGuides;
  };

  const quickPrompts = [t.qp1, t.qp2, t.qp3];

  return (
    <>
      {/* Global Floating Voice Chat Launcher */}
      {!open && (
        <button
          onClick={onToggle}
          aria-label="Open EcoLens Voice Chat"
          className="group fixed bottom-5 right-4 z-50 flex items-center gap-2 rounded-full bg-gradient-to-br from-emerald-500 via-emerald-600 to-teal-800 px-4 py-3.5 text-sm font-bold text-white shadow-[0_14px_34px_-8px_rgba(6,78,59,0.55)] ring-2 ring-white/40 transition-all duration-300 hover:-translate-y-1 hover:shadow-[0_20px_40px_-8px_rgba(16,185,129,0.6)] md:bottom-6 md:right-6"
        >
          <MessageCircle className="h-5 w-5 transition-transform group-hover:scale-110" />
          <span className="hidden sm:inline">{t.chatBtnLabel}</span>
          <span className="flex h-6 w-6 items-center justify-center rounded-full bg-white/20 ring-1 ring-white/30">
            <Mic className="h-3 w-3" />
          </span>
        </button>
      )}

      {/* Slide-Over Chat Drawer */}
      {open && (
        <div className="fixed inset-0 z-50 flex justify-end bg-slate-950/25 backdrop-blur-[2px]">
          <div className="flex h-full w-full max-w-md flex-col border-l border-emerald-950/10 bg-[#f7faf8] shadow-2xl">
            {/* Drawer Header */}
            <div className="flex items-center justify-between border-b border-emerald-950/[0.07] bg-white/90 px-4 py-3 backdrop-blur">
              <div className="flex items-center gap-2.5">
                <span className="flex h-9 w-9 items-center justify-center rounded-2xl bg-gradient-to-br from-emerald-500 to-emerald-800 text-white">
                  <MessageCircle className="h-4.5 w-4.5 h-[18px] w-[18px]" />
                </span>
                <div>
                  <h2 className="text-sm font-bold text-slate-900">{t.chatTitle}</h2>
                  <p className="text-[11px] font-medium text-emerald-700">
                    RAG • {LANGUAGES.find((l) => l.code === language)?.name}
                  </p>
                </div>
              </div>
              <div className="flex items-center gap-1">
                <button
                  onClick={startNewChat}
                  title="New chat"
                  className="rounded-xl p-2 text-slate-500 transition hover:bg-emerald-50 hover:text-emerald-800"
                >
                  <Plus className="h-4 w-4" />
                </button>
                <button
                  onClick={() => {
                    stopSpeaking();
                    onToggle();
                  }}
                  aria-label="Close chat"
                  className="rounded-xl p-2 text-slate-500 transition hover:bg-slate-100 hover:text-slate-900"
                >
                  <X className="h-4 w-4" />
                </button>
              </div>
            </div>

            {/* Session Chips */}
            {sessions.length > 0 && (
              <div className="flex gap-1.5 overflow-x-auto border-b border-emerald-950/5 bg-white/60 px-3 py-2">
                {sessions.slice(0, 6).map((s) => (
                  <button
                    key={s.id}
                    onClick={() => loadSession(s.id)}
                    className={`group flex shrink-0 items-center gap-1.5 rounded-full border px-2.5 py-1 text-[11px] font-medium transition ${
                      sessionId === s.id
                        ? "border-emerald-300 bg-emerald-50 text-emerald-900"
                        : "border-slate-200 bg-white text-slate-600 hover:border-emerald-200"
                    }`}
                  >
                    <span className="max-w-[110px] truncate">{s.title}</span>
                    <Trash2
                      onClick={(e) => deleteSession(s.id, e)}
                      className="h-3 w-3 opacity-40 hover:text-rose-600 hover:opacity-100"
                    />
                  </button>
                ))}
              </div>
            )}

            {/* Linked Scan Context */}
            {linkedItem?.name && (
              <div className="flex items-center justify-between gap-2 bg-emerald-50/90 px-4 py-2 text-xs text-emerald-900 border-b border-emerald-100">
                <span className="truncate">
                  {t.discussingScan} <strong>{linkedItem.name}</strong>
                </span>
                <button
                  onClick={onClearLinked}
                  className="text-emerald-700 underline hover:text-emerald-950"
                >
                  {t.clear}
                </button>
              </div>
            )}

            {/* Messages */}
            <div className="flex-1 space-y-3 overflow-y-auto px-4 py-4">
              {!isAuthenticated && (
                <div className="space-y-4 rounded-3xl border border-emerald-200/80 bg-white p-6 text-center shadow-sm">
                  <span className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-emerald-100 text-emerald-700">
                    <Lock className="h-6 w-6" />
                  </span>
                  <div>
                    <p className="text-sm font-extrabold text-emerald-950">{t.privateChatTitle}</p>
                    <p className="mt-1.5 text-xs leading-relaxed text-slate-600">
                      {t.privateChatSub}
                    </p>
                  </div>
                  <div className="flex flex-wrap justify-center gap-2 pt-1">
                    <button
                      onClick={() => openLogin(t.authReasonChat)}
                      className="eco-btn-primary px-4 py-2 text-xs"
                    >
                      {t.signIn}
                    </button>
                    <button
                      onClick={() => openSignup(t.authReasonChat)}
                      className="eco-btn-ghost px-4 py-2 text-xs"
                    >
                      {t.signUp}
                    </button>
                  </div>
                </div>
              )}

              {isAuthenticated && messages.length === 0 && (
                <div className="space-y-4 pt-6 text-center">
                  <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-emerald-100 text-emerald-700">
                    <Mic className="h-6 w-6" />
                  </div>
                  <div>
                    <p className="text-sm font-bold text-slate-800">{t.chatIntroTitle}</p>
                    <p className="mt-1 text-xs text-slate-500">{t.chatIntroSub}</p>
                  </div>
                  <div className="flex flex-col gap-2 pt-2">
                    {quickPrompts.map((qp) => (
                      <button
                        key={qp}
                        onClick={() => sendMessage(qp)}
                        className="rounded-2xl border border-emerald-950/10 bg-white px-3.5 py-2.5 text-left text-xs font-medium text-slate-700 transition hover:border-emerald-300 hover:bg-emerald-50/60"
                      >
                        {qp}
                      </button>
                    ))}
                  </div>
                </div>
              )}

              {messages.map((m, idx) => {
                const isUser = m.role === "user";
                return (
                  <div
                    key={idx}
                    className={`flex ${isUser ? "justify-end" : "justify-start"} animate-fade-up`}
                  >
                    <div
                      className={`max-w-[88%] min-w-0 overflow-hidden rounded-2xl px-3.5 py-2.5 text-sm leading-relaxed shadow-sm break-words ${
                        isUser
                          ? "bg-gradient-to-br from-emerald-600 to-emerald-800 text-white"
                          : "border border-emerald-950/[0.06] bg-white text-slate-800"
                      }`}
                    >
                      {isUser ? (
                        <p className="whitespace-pre-wrap break-words [overflow-wrap:anywhere]">
                          {m.content}
                        </p>
                      ) : (
                        <RichChatContent text={m.content} />
                      )}
                      {!isUser && (
                        <div className="mt-2 flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 pt-1.5">
                          <div className="flex flex-wrap gap-1">
                            {(m.rag_sources || []).slice(0, 2).map((src, sIdx) => (
                              <span
                                key={sIdx}
                                className="inline-flex items-center gap-1 rounded-full bg-slate-100 px-2 py-0.5 text-[10px] text-slate-500"
                              >
                                <BookOpen className="h-2.5 w-2.5 text-emerald-600" />
                                {sourceLabel(src)}
                              </span>
                            ))}
                          </div>
                          <button
                            onClick={() => speakMessage(m.content, idx)}
                            title={speakingIdx === idx ? "Stop reading" : "Read aloud"}
                            className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[11px] font-semibold transition ${
                              speakingIdx === idx
                                ? "bg-rose-50 text-rose-700"
                                : "bg-emerald-50 text-emerald-700 hover:bg-emerald-100"
                            }`}
                          >
                            {speakingIdx === idx ? (
                              <>
                                <VolumeX className="h-3 w-3" /> {t.stop}
                              </>
                            ) : (
                              <>
                                <Volume2 className="h-3 w-3" /> {t.listen}
                              </>
                            )}
                          </button>
                        </div>
                      )}
                      {isUser && m.input_mode === "voice" && (
                        <span className="mt-1 inline-flex items-center gap-1 text-[10px] opacity-80">
                          <Mic className="h-2.5 w-2.5" /> {t.voiceMsg}
                        </span>
                      )}
                    </div>
                  </div>
                );
              })}

              {(sending || transcribing) && (
                <div className="flex items-center gap-2 text-xs font-medium text-emerald-800">
                  <Loader2 className="h-4 w-4 animate-spin" />
                  {transcribing ? t.transcribing : t.thinking}
                </div>
              )}

              {error && (
                <div className="rounded-xl border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-800">
                  {error}
                </div>
              )}
              <div ref={endRef} />
            </div>

            {/* Composer with Pulsing Voice Mic */}
            <div className="border-t border-emerald-950/[0.08] bg-white p-3">
              {recording && (
                <div className="mb-2 flex items-center justify-center gap-2.5 rounded-2xl border border-rose-200 bg-rose-50 py-2 text-xs font-bold text-rose-700">
                  <span className="flex h-5 items-center gap-1">
                    <span className="w-1 animate-eq-1 rounded-full bg-rose-500" />
                    <span className="w-1 animate-eq-2 rounded-full bg-rose-500" />
                    <span className="w-1 animate-eq-3 rounded-full bg-rose-500" />
                  </span>
                  {t.recording}
                </div>
              )}
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  sendMessage(input, "text");
                }}
                className="flex items-center gap-2"
              >
                <div className="relative">
                  {recording && (
                    <span className="absolute inset-0 animate-pulse-ring rounded-2xl bg-rose-400" />
                  )}
                  <button
                    type="button"
                    onClick={startVoiceRecording}
                    aria-label={recording ? "Stop voice recording" : "Start voice recording"}
                    className={`relative flex h-11 w-11 items-center justify-center rounded-2xl transition ${
                      recording
                        ? "bg-rose-600 text-white shadow-md"
                        : "bg-emerald-50 text-emerald-700 hover:bg-emerald-100"
                    }`}
                  >
                    {recording ? <Square className="h-4 w-4" /> : <Mic className="h-5 w-5" />}
                  </button>
                </div>

                <input
                  value={input}
                  onChange={(e) => setInput(e.target.value)}
                  placeholder={t.chatPlaceholder}
                  disabled={recording || transcribing}
                  className="eco-input flex-1 py-2.5"
                />

                <button
                  type="submit"
                  disabled={!input.trim() || sending || recording}
                  aria-label="Send message"
                  className="flex h-11 w-11 shrink-0 items-center justify-center rounded-2xl bg-emerald-700 text-white transition hover:bg-emerald-600 disabled:opacity-40"
                >
                  <Send className="h-4 w-4" />
                </button>
              </form>
            </div>
          </div>
        </div>
      )}
    </>
  );
}
