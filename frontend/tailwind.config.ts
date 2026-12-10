import type { Config } from "tailwindcss";

const config: Config = {
  content: [
    "./src/pages/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/components/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/app/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      fontFamily: {
        sans: ['"DM Sans"', "ui-sans-serif", "system-ui", "-apple-system", "Segoe UI", "sans-serif"],
        display: ['"Bricolage Grotesque"', '"DM Sans"', "ui-sans-serif", "system-ui", "sans-serif"],
        mono: ['"DM Mono"', "ui-monospace", "SFMono-Regular", "Menlo", "monospace"],
      },
      colors: {
        // Warm "ink on paper" scale replaces the default cool slate everywhere
        slate: {
          50: "#faf7f0",
          100: "#f3eee3",
          200: "#e7dfcf",
          300: "#d3c8b2",
          400: "#a89d86",
          500: "#7d7461",
          600: "#5c5445",
          700: "#403a30",
          800: "#2a261f",
          900: "#1a1712",
          950: "#0f0d0a",
        },
        // Tangerine replaces default indigo as the brand accent
        indigo: {
          50: "#fff1ea",
          100: "#ffdfd0",
          200: "#ffc0a3",
          300: "#ff9a6b",
          400: "#ff7a3d",
          500: "#ff5f1f",
          600: "#e8480a",
          700: "#c03904",
          800: "#9a2f06",
          900: "#7a2508",
        },
        ink: "#1a1712",
        paper: "#f4eee1",
        tangerine: "#ff5f1f",
        butter: "#ffd84d",
        mint: "#b9f0c8",
        lilac: "#d6c9ff",
        skyblue: "#bfe3ff",
      },
      boxShadow: {
        pop: "3px 3px 0 0 #1a1712",
        "pop-sm": "2px 2px 0 0 #1a1712",
        "pop-lg": "6px 6px 0 0 #1a1712",
        "pop-orange": "3px 3px 0 0 #ff5f1f",
      },
      keyframes: {
        rise: {
          "0%": { opacity: "0", transform: "translateY(10px)" },
          "100%": { opacity: "1", transform: "translateY(0)" },
        },
        wobble: {
          "0%,100%": { transform: "rotate(-4deg)" },
          "50%": { transform: "rotate(-2deg) translateY(-4px)" },
        },
      },
      animation: {
        rise: "rise 0.45s ease both",
        wobble: "wobble 6s ease-in-out infinite",
      },
    },
  },
  plugins: [],
};
export default config;
