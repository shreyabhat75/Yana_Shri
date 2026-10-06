/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      fontFamily: {
        display: ["'Playfair Display'", "serif"],
        body: ["'Source Sans 3'", "sans-serif"],
      },
      colors: {
        night: {
          950: "#0a0a0c",
          900: "#101016",
          800: "#161622",
          700: "#1d1d2b",
          600: "#24243a",
        },
        aurora: {
          400: "#5eead4",
          500: "#34d399",
          600: "#10b981",
        },
        ember: {
          400: "#f59e0b",
          500: "#f97316",
        },
        rose: {
          500: "#f43f5e",
        },
      },
      boxShadow: {
        glow: "0 0 40px rgba(94, 234, 212, 0.25)",
        glass: "0 12px 32px rgba(0, 0, 0, 0.35)",
        "glass-light": "0 4px 24px rgba(0, 0, 0, 0.06)",
      },
      borderRadius: {
        "2xl": "1.25rem",
        "3xl": "1.75rem",
      },
    },
  },
  plugins: [],
};