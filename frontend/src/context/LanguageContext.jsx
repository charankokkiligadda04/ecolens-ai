import { createContext, useContext, useState } from "react";

export const LANGUAGES = [
  { code: "en", label: "EN", name: "English", bcp47: "en-IN" },
  { code: "te", label: "తె", name: "తెలుగు", bcp47: "te-IN" },
  { code: "hi", label: "हिं", name: "हिन्दी", bcp47: "hi-IN" },
  { code: "ta", label: "த", name: "தமிழ்", bcp47: "ta-IN" },
  { code: "kn", label: "ಕ", name: "ಕನ್ನಡ", bcp47: "kn-IN" },
];

const UI_COPY = {
  en: {
    navScan: "Scan",
    navTools: "Tools",
    navInsights: "Insights",
    navLearn: "Learn",
    heroBadge: "AI Vision + RAG • 5-Bin Smart Guidance",
    heroTitle: "Snap your waste. Know the right bin in seconds.",
    heroSub:
      "Upload any photo or describe an item. Get instant classification, why it belongs there, safe disposal steps, reuse tips, and voice help in your language.",
    dropTitle: "Drop a waste photo here",
    dropSub: "or click to browse • camera friendly • JPG, PNG, WebP",
    analyzeBtn: "Analyze Waste",
    textPlaceholder: "Or describe any item (e.g., oily pizza box, old phone battery, milk packet)...",
    askChat: "Ask Eco-Chat",
    chatTitle: "EcoLens Voice Chat",
    chatPlaceholder: "Ask a question or tap mic to speak...",
    recording: "Listening... tap to stop",
  },
  te: {
    navScan: "స్కాన్",
    navTools: "టూల్స్",
    navInsights: "నివేదికలు",
    navLearn: "నేర్చుకో",
    heroBadge: "AI విజన్ + RAG • 5 డబ్బాల సరైన మార్గదర్శనం",
    heroTitle: "మీ చెత్త ఫోటో పెట్టండి. సరైన డబ్బా క్షణాల్లో తెలుసుకోండి.",
    heroSub:
      "ఏదైనా ఫోటో అప్‌లోడ్ చేయండి లేదా టైప్ చేయండి. సరైన విభాగం, కారణం, సురక్షిత పారవేసే విధానం మరియు వాయిస్ సహాయం తెలుగులో పొందండి.",
    dropTitle: "చెత్త ఫోటోను ఇక్కడ డ్రాప్ చేయండి",
    dropSub: "లేదా క్లిక్ చేసి ఎంచుకోండి • కెమెరా సపోర్ట్ • JPG, PNG, WebP",
    analyzeBtn: "విశ్లేషించండి",
    textPlaceholder: "లేదా వస్తువు పేరు రాయండి (ఉదా: ఆయిల్ ఉన్న పిజ్జా బాక్స్, పాత ఫోన్ బ్యాటరీ)...",
    askChat: "చాట్‌లో అడగండి",
    chatTitle: "EcoLens వాయిస్ చాట్",
    chatPlaceholder: "ప్రశ్న అడగండి లేదా మైక్ నొక్కి మాట్లాడండి...",
    recording: "వింటున్నాను... ఆపడానికి నొక్కండి",
  },
  hi: {
    navScan: "स्कैन",
    navTools: "टूल्स",
    navInsights: "रिपोर्ट",
    navLearn: "सीखें",
    heroBadge: "AI विज़न + RAG • 5-बिन स्मार्ट मार्गदर्शन",
    heroTitle: "कचरे की फोटो डालें। सेकंडों में सही डस्टबिन जानें।",
    heroSub:
      "कोई भी फोटो अपलोड करें या लिखकर पूछें। तुरंत श्रेणी, कारण, सुरक्षित निपटान, पुनः उपयोग टिप्स और हिंदी में वॉइस सहायता पाएं।",
    dropTitle: "कचरे की फोटो यहाँ ड्रॉप करें",
    dropSub: "या चुनने के लिए क्लिक करें • कैमरा सपोर्ट • JPG, PNG, WebP",
    analyzeBtn: "विश्लेषण करें",
    textPlaceholder: "या किसी वस्तु का नाम लिखें (जैसे: तेलीय पिज़्ज़ा बॉक्स, पुरानी फोन बैटरी)...",
    askChat: "इको-चैट से पूछें",
    chatTitle: "EcoLens वॉइस चैट",
    chatPlaceholder: "सवाल पूछें या माइक दबाकर बोलें...",
    recording: "सुन रहा हूँ... रोकने के लिए दबाएं",
  },
};

const LanguageContext = createContext(null);

export function LanguageProvider({ children }) {
  const [language, setLanguage] = useState(() => {
    try {
      return localStorage.getItem("ecolens_lang") || "en";
    } catch {
      return "en";
    }
  });

  const updateLanguage = (code) => {
    setLanguage(code);
    try {
      localStorage.setItem("ecolens_lang", code);
    } catch {
      // ignore storage errors
    }
  };

  const langObj = LANGUAGES.find((l) => l.code === language) || LANGUAGES[0];
  const t = UI_COPY[language] || UI_COPY.en;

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
