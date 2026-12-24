import { createContext, useContext, useEffect, useState } from "react";
import { api, clearAuthToken, getAuthToken, setAuthSession } from "../api/client";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(() => {
    try {
      const raw = localStorage.getItem("ecolens_user");
      return raw ? JSON.parse(raw) : null;
    } catch {
      return null;
    }
  });
  const [authModalOpen, setAuthModalOpen] = useState(false);
  const [authMode, setAuthMode] = useState("login"); // "login" | "signup"
  const [authReason, setAuthReason] = useState("");

  useEffect(() => {
    const token = getAuthToken();
    if (!token) return;
    api
      .me(token)
      .then((profile) => {
        setUser(profile);
        setAuthSession(token, profile);
      })
      .catch(() => {
        clearAuthToken();
        setUser(null);
      });
  }, []);

  const openLogin = (reason = "") => {
    setAuthReason(reason);
    setAuthMode("login");
    setAuthModalOpen(true);
  };

  const openSignup = (reason = "") => {
    setAuthReason(reason);
    setAuthMode("signup");
    setAuthModalOpen(true);
  };

  const requireAuth = (reason = "") => {
    if (user && getAuthToken()) return true;
    openLogin(reason);
    return false;
  };

  const closeAuth = () => {
    setAuthModalOpen(false);
    setAuthReason("");
  };

  const login = async (email, password) => {
    const res = await api.login({ email, password });
    setAuthSession(res.token, res.user);
    setUser(res.user);
    setAuthModalOpen(false);
    setAuthReason("");
    return res.user;
  };

  const signup = async (name, email, password, preferred_language) => {
    const res = await api.signup({ name, email, password, preferred_language });
    setAuthSession(res.token, res.user);
    setUser(res.user);
    setAuthModalOpen(false);
    setAuthReason("");
    return res.user;
  };

  const logout = () => {
    clearAuthToken();
    setUser(null);
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        isAuthenticated: Boolean(user && getAuthToken()),
        authModalOpen,
        authMode,
        authReason,
        setAuthMode,
        openLogin,
        openSignup,
        requireAuth,
        closeAuth,
        login,
        signup,
        logout,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used within AuthProvider");
  return ctx;
}
