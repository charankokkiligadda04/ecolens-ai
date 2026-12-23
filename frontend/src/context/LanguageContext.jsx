import { createContext, useContext, useState } from "react";
import { LANGUAGES, TRANSLATIONS } from "./translations";

export { LANGUAGES };

const LanguageContext = createContext(null);

export function LanguageProvider({ children }) {
  // Always open in English by default when the application starts
  const [language, setLanguage] = useState("en");

  const updateLanguage = (code) => {
    const safe = TRANSLATIONS[code] ? code : "en";
    setLanguage(safe);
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
