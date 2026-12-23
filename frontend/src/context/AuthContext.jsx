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
        // Token expired/invalid — fall back cleanly to guest mode
        clearAuthToken();
        setUser(null);
      });
  }, []);

  const openLogin = () => {
    setAuthMode("login");
    setAuthModalOpen(true);
  };

  const openSignup = () => {
    setAuthMode("signup");
    setAuthModalOpen(true);
  };

  const closeAuth = () => setAuthModalOpen(false);

  const login = async (email, password) => {
    const res = await api.login({ email, password });
    setAuthSession(res.token, res.user);
    setUser(res.user);
    setAuthModalOpen(false);
    return res.user;
  };

  const signup = async (name, email, password, preferred_language) => {
    const res = await api.signup({ name, email, password, preferred_language });
    setAuthSession(res.token, res.user);
    setUser(res.user);
    setAuthModalOpen(false);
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
        authModalOpen,
        authMode,
        setAuthMode,
        openLogin,
        openSignup,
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
