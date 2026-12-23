import { createContext, useContext, useState } from "react";
import { LANGUAGES, TRANSLATIONS } from "./translations";

export { LANGUAGES };

const LanguageContext = createContext(null);

export function LanguageProvider({ children }) {
  // Always open in English by default unless the user explicitly changed it
  const [language, setLanguage] = useState(() => {
    try {
      const saved = localStorage.getItem("ecolens_lang");
      return saved && TRANSLATIONS[saved] ? saved : "en";
    } catch {
      return "en";
    }
  });

  const updateLanguage = (code) => {
    const safe = TRANSLATIONS[code] ? code : "en";
    setLanguage(safe);
    try {
      localStorage.setItem("ecolens_lang", safe);
    } catch {
      // ignore storage errors
    }
  };

  const langObj = LANGUAGES.find((l) => l.code === language) || LANGUAGES[0];
  const t = TRANSLATIONS[language] || TRANSLATIONS.en;

  return (
    <LanguageContext.Provider value={{ language, setLanguage: updateLanguage, langObj, t }}>
      {children}
    </LanguageContext.Provider>
  );
}

export function useLanguage() {
  const ctx = useContext(LanguageContext);
  if (!ctx) throw new Error("useLanguage must be used within LanguageProvider");
  return ctx;
}
