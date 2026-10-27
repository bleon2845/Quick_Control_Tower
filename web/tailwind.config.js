/** @type {import('tailwindcss').Config} */
module.exports = {
  content: [
    "./src/pages/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/components/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/app/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/lib/**/*.{js,ts,jsx,tsx}",
    "./src/features/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        quick: {
          yellow: "#FDD402",
          "yellow-dark": "#E5BF02",
          "yellow-light": "#FEE566",
          black: "#0A0A0A",
          "gray-dark": "#1A1A1A",
          "gray-medium": "#2A2A2A",
          "gray-light": "#888888",
        },
        ledger: {
          paper: "var(--ledger-paper)",
          surface: "var(--ledger-surface)",
          rule: "var(--ledger-rule)",
          "rule-soft": "var(--ledger-rule-soft)",
          ink: "var(--ledger-ink)",
          "ink-2": "var(--ledger-ink-2)",
          "ink-3": "var(--ledger-ink-3)",
          pos: "var(--ledger-pos)",
          "pos-bg": "var(--ledger-pos-bg)",
          mid: "var(--ledger-mid)",
          "mid-bar": "var(--ledger-mid-bar)",
          "mid-bg": "var(--ledger-mid-bg)",
          neg: "var(--ledger-neg)",
          "neg-bg": "var(--ledger-neg-bg)",
          neutral: "var(--ledger-neutral)",
          "neutral-bg": "var(--ledger-neutral-bg)",
        },
      },
      fontFamily: {
        sans: ["var(--font-inter)", "system-ui", "sans-serif"],
        display: ["var(--font-outfit)", "system-ui", "sans-serif"],
        serif: ["var(--font-serif)", "Georgia", "serif"],
      },
      backgroundImage: {
        "grid-pattern":
          "linear-gradient(rgba(253,212,2,0.03) 1px, transparent 1px), linear-gradient(90deg, rgba(253,212,2,0.03) 1px, transparent 1px)",
        "hero-glow":
          "radial-gradient(ellipse 80% 50% at 50% -20%, rgba(253,212,2,0.15), transparent)",
      },
      animation: {
        "fade-in": "fadeIn 0.6s ease-out forwards",
        "slide-up": "slideUp 0.6s ease-out forwards",
        "pulse-glow": "pulseGlow 3s ease-in-out infinite",
      },
      keyframes: {
        fadeIn: {
          "0%": { opacity: "0" },
          "100%": { opacity: "1" },
        },
        slideUp: {
          "0%": { opacity: "0", transform: "translateY(20px)" },
          "100%": { opacity: "1", transform: "translateY(0)" },
        },
        pulseGlow: {
          "0%, 100%": { opacity: "0.4" },
          "50%": { opacity: "0.8" },
        },
      },
    },
  },
  plugins: [],
};
