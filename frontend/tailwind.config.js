/** @type {import('tailwindcss').Config} */
export default {
  darkMode: "class",
  darkMode: "class",
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      fontFamily: {
        sans: [
          '"Space Grotesk"',
          '"Noto Sans Telugu"',
          '"Noto Sans Devanagari"',
          "system-ui",
          "sans-serif",
        ],
        display: [
          '"Space Grotesk"',
          '"Noto Sans Telugu"',
          '"Noto Sans Devanagari"',
          "system-ui",
          "sans-serif",
        ],
        mono: [
          '"JetBrains Mono"',
          "ui-monospace",
          "SFMono-Regular",
          "Menlo",
          "monospace",
        ],
      },
      colors: {
        eco: {
          50: "#ecfeff",
          100: "#cffafe",
          200: "#a5f3fc",
          300: "#67e8f9",
          400: "#22d3ee",
          500: "#06b6d4",
          600: "#0891b2",
          700: "#0e7490",
          800: "#155e75",
          900: "#164e63",
          950: "#083344",
        },
        night: {
          50: "#f1f5f9",
          100: "#e2e8f0",
          200: "#cbd5e1",
          300: "#94a3b8",
          400: "#64748b",
          500: "#475569",
          600: "#334155",
          700: "#1e293b",
          800: "#0f172a",
          900: "#020617",
          950: "#010409",
        },
      },
      boxShadow: {
        glass:
          "0 1px 0 0 rgba(255,255,255,0.85) inset, 0 12px 36px -14px rgba(8, 51, 68, 0.18), 0 4px 12px -4px rgba(15, 23, 42, 0.05)",
        "glass-hover":
          "0 1px 0 0 rgba(255,255,255,0.95) inset, 0 22px 48px -16px rgba(8, 145, 178, 0.25), 0 8px 20px -6px rgba(6, 182, 212, 0.12)",
        glow: "0 0 0 1px rgba(6, 182, 212, 0.3), 0 18px 46px -14px rgba(6, 182, 212, 0.35)",
        console: "0 16px 40px -18px rgba(2, 6, 23, 0.55)",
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
        pageIn: {
          "0%": { opacity: "0", transform: "translateY(14px)" },
          "100%": { opacity: "1", transform: "translateY(0)" },
        },
        sweep: {
          "0%": { transform: "translateX(-120%)" },
          "100%": { transform: "translateX(320%)" },
        },
        menuIn: {
          "0%": { opacity: "0", transform: "translateY(-8px) scale(0.97)" },
          "100%": { opacity: "1", transform: "translateY(0) scale(1)" },
        },
        scanline: {
          "0%": { transform: "translateY(-10vh)", opacity: "0" },
          "10%": { opacity: "0.55" },
          "90%": { opacity: "0.55" },
          "100%": { transform: "translateY(110vh)", opacity: "0" },
        },
        gridShift: {
          "0%": { backgroundPosition: "0 0" },
          "100%": { backgroundPosition: "48px 48px" },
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
        "page-in": "pageIn 0.4s cubic-bezier(0.16, 1, 0.3, 1) both",
        "menu-in": "menuIn 0.22s cubic-bezier(0.16, 1, 0.3, 1) both",
        sweep: "sweep 3.2s ease-in-out infinite",
        scanline: "scanline 9s linear infinite",
        "grid-shift": "gridShift 8s linear infinite",
      },
    },
  },
  plugins: [],
};