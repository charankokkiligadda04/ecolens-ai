/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      fontFamily: {
        sans: [
          '"Plus Jakarta Sans"',
          '"Noto Sans Telugu"',
          '"Noto Sans Devanagari"',
          "system-ui",
          "sans-serif",
        ],
      },
      colors: {
        eco: {
          50: "#ecfdf5",
          100: "#d1fae5",
          200: "#a7f3d0",
          500: "#10b981",
          600: "#059669",
          700: "#047857",
          800: "#065f46",
          900: "#064e3b",
          950: "#022c22",
        },
      },
      boxShadow: {
        glass:
          "0 1px 0 0 rgba(255,255,255,0.85) inset, 0 12px 36px -14px rgba(6, 78, 59, 0.14), 0 4px 12px -4px rgba(15, 23, 42, 0.04)",
        "glass-hover":
          "0 1px 0 0 rgba(255,255,255,0.95) inset, 0 22px 48px -16px rgba(6, 78, 59, 0.22), 0 8px 20px -6px rgba(16, 185, 129, 0.10)",
        glow: "0 0 0 1px rgba(16, 185, 129, 0.25), 0 18px 46px -14px rgba(16, 185, 129, 0.32)",
      },
      keyframes: {
        scanBeam: {
          "0%": { top: "0%", opacity: "0" },
          "12%": { opacity: "1" },
          "88%": { opacity: "1" },
          "100%": { top: "97%", opacity: "0" },
        },
        fadeUp: {
          "0%": { opacity: "0", transform: "translateY(12px)" },
          "100%": { opacity: "1", transform: "translateY(0)" },
        },
        floatSlow: {
          "0%, 100%": { transform: "translateY(0px)" },
          "50%": { transform: "translateY(-6px)" },
        },
        pulseRing: {
          "0%": { transform: "scale(1)", opacity: "0.7" },
          "100%": { transform: "scale(1.65)", opacity: "0" },
        },
        eqBar: {
          "0%, 100%": { height: "6px" },
          "50%": { height: "18px" },
        },
      },
      animation: {
        "scan-beam": "scanBeam 1.85s ease-in-out infinite",
        "fade-up": "fadeUp 0.42s cubic-bezier(0.16, 1, 0.3, 1) both",
        "float-slow": "floatSlow 4.5s ease-in-out infinite",
        "pulse-ring": "pulseRing 1.4s ease-out infinite",
        "eq-1": "eqBar 0.75s ease-in-out infinite",
        "eq-2": "eqBar 0.75s ease-in-out 0.18s infinite",
        "eq-3": "eqBar 0.75s ease-in-out 0.36s infinite",
      },
    },
  },
  plugins: [],
};
