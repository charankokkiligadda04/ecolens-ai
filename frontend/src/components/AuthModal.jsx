import { useState } from "react";
import { Leaf, Loader2, Lock, Mail, Moon, Sun, User, X } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { useLanguage } from "../context/LanguageContext";
import { useTheme } from "../context/ThemeContext";

export function AuthModal() {
  const { authModalOpen, authMode, authReason, setAuthMode, closeAuth, login, signup } = useAuth();
  const { language, setLanguage, t } = useLanguage();
  const { isDark, toggleTheme } = useTheme();
  console.log("AUTH MODAL RENDER");  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  if (!authModalOpen) return null;

  const isSignup = authMode === "signup";

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      if (isSignup) {
        await signup(name.trim(), email.trim(), password, language);
      } else {
        const loggedUser = await login(email.trim(), password);
        if (loggedUser?.preferred_language) {
          setLanguage(loggedUser.preferred_language);
        }
      }
      setPassword("");
    } catch (err) {
      setError(err.message || t.errGeneric);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label={isSignup ? t.signUp : t.signIn}
      className={`fixed inset-0 z-[60] flex items-center justify-center p-4 backdrop-blur-sm ${
        isDark ? "bg-night-950/80" : "bg-slate-950/35"
      }`}
    >
      <div
        className={`eco-card relative w-full max-w-md animate-fade-up overflow-hidden p-6 shadow-2xl transition-colors duration-300 sm:p-7 ${
          isDark ? "bg-night-900/95 ring-night-700/60" : "bg-white/95"
        }`}
      >
        <button
          onClick={closeAuth}
          aria-label="Close"
          className={`absolute right-4 top-4 rounded-xl p-2 transition hover:bg-slate-100 ${
            isDark ? "text-night-300 hover:bg-night-700 hover:text-white" : "text-slate-400 hover:text-slate-700"
          }`}
        >
          <X className="h-4 w-4" />
        </button>

        <div className="mb-5 text-center">
          <span className="mx-auto mb-3 flex h-12 w-12 items-center justify-center rounded-2xl bg-gradient-to-br from-emerald-500 to-teal-700 text-white shadow-lg shadow-emerald-900/20">
            <Leaf className="h-6 w-6" />
          </span>
          <h2 className={`text-xl font-extrabold ${isDark ? "text-white" : "text-emerald-950"}`}>
            {isSignup ? t.authCreateTitle : t.authWelcomeBack}
          </h2>
          <p className={`mt-1 text-xs leading-relaxed ${isDark ? "text-night-300" : "text-slate-500"}`}>
            {t.authSub}
          </p>
        </div>

        {authReason && (
          <div
            className={`mb-4 flex items-start gap-2 rounded-2xl border px-3.5 py-2.5 text-xs font-semibold ${
              isDark
                ? "border-emerald-400/30 bg-emerald-500/10 text-emerald-200"
                : "border-emerald-200 bg-emerald-50/85 text-emerald-900"
            }`}
          >
            <Lock className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-600" />
            <span>{authReason}</span>
          </div>
        )}

        {/* Clean Toggle Pills */}
        <div
          className={`mb-5 grid grid-cols-2 rounded-full p-1 ${
            isDark ? "bg-night-800" : "bg-emerald-950/[0.05]"
          }`}
        >
          <button
            type="button"
            onClick={() => {
              setAuthMode("login");
              setError("");
            }}
            className={`rounded-full py-1.5 text-xs font-bold transition ${
              !isSignup
                ? isDark
                  ? "bg-night-700 text-white shadow-sm"
                  : "bg-white text-emerald-900 shadow-sm"
                : isDark
                  ? "text-night-300"
                  : "text-slate-600"
            }`}
          >
            {t.signIn}
          </button>
          <button
            type="button"
            onClick={() => {
              setAuthMode("signup");
              setError("");
            }}
            className={`rounded-full py-1.5 text-xs font-bold transition ${
              isSignup
                ? isDark
                  ? "bg-night-700 text-white shadow-sm"
                  : "bg-white text-emerald-900 shadow-sm"
                : isDark
                  ? "text-night-300"
                  : "text-slate-600"
            }`}
          >
            {t.signUp}
          </button>
        </div>

        <form onSubmit={handleSubmit} className="space-y-3.5">
          {isSignup && (
            <div>
              <label className={`mb-1 block text-xs font-bold ${isDark ? "text-night-200" : "text-slate-600"}`}>
                {t.nameLabel}
              </label>
              <div className="relative">
                <User className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
                <input
                  required
                  minLength={2}
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder={t.namePlaceholder}
                  className="eco-input pl-10"
                />
              </div>
            </div>
          )}

          <div>
            <label className={`mb-1 block text-xs font-bold ${isDark ? "text-night-200" : "text-slate-600"}`}>
              {t.emailLabel}
            </label>
            <div className="relative">
              <Mail className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder={t.emailPlaceholder}
                className="eco-input pl-10"
              />
            </div>
          </div>

          <div>
            <label className={`mb-1 block text-xs font-bold ${isDark ? "text-night-200" : "text-slate-600"}`}>
              {t.passwordLabel}
            </label>
            <div className="relative">
              <Lock className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
              <input
                type="password"
                required
                minLength={isSignup ? 6 : 1}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder={t.passwordPlaceholder}
                className="eco-input pl-10"
              />
            </div>
          </div>

          {error && (
            <p
              className={`rounded-xl border px-3 py-2 text-xs font-medium ${
                isDark ? "border-rose-400/40 bg-rose-500/10 text-rose-300" : "border-rose-200 bg-rose-50 text-rose-800"
              }`}
            >
              {error}
            </p>
          )}

          <button type="submit" disabled={loading} className="eco-btn-primary w-full">
            {loading && <Loader2 className="h-4 w-4 animate-spin" />}
            {isSignup ? t.signUp : t.signIn}
          </button>
        </form>

        <div className={`mt-4 flex flex-col items-center gap-2 text-xs ${isDark ? "text-night-300" : "text-slate-500"}`}>
          <p>
            {isSignup ? t.haveAccount : t.noAccount}{" "}
            <button
              type="button"
              onClick={() => {
                setAuthMode(isSignup ? "login" : "signup");
                setError("");
              }}
              className={`font-bold hover:underline ${isDark ? "text-cyan-300" : "text-emerald-700"}`}
            >
              {isSignup ? t.signIn : t.signUp}
            </button>
          </p>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={closeAuth}
              className={`text-[11px] font-medium hover:opacity-80 ${isDark ? "text-night-300" : "text-slate-400"}`}
            >
              {t.browseOnly || t.continueGuest}
            </button>
            <span aria-hidden="true">•</span>
            <button
              type="button"
              onClick={toggleTheme}
              aria-label={isDark ? "Switch to light mode" : "Switch to dark mode"}
              className={`text-[11px] font-medium hover:opacity-80 ${isDark ? "text-night-300" : "text-slate-400"}`}
            >
              {isDark ? <Sun className="inline h-3 w-3" /> : <Moon className="inline h-3 w-3" />}{" "}
              {isDark ? "Light" : "Dark"}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}