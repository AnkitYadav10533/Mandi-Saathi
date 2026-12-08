import type { Config } from "tailwindcss";

const config: Config = {
  content: [
    "./app/**/*.{ts,tsx}",
    "./components/**/*.{ts,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        // Earthy, trustworthy agricultural palette.
        brand: {
          50: "#f1f8f0",
          100: "#dcefd9",
          200: "#bbdfb5",
          500: "#2f7d32",
          600: "#246626",
          700: "#1d511f",
          900: "#0f2a10",
        },
        soil: "#6b4f2a",
        wheat: "#e5b84b",
      },
      fontFamily: {
        sans: ["var(--font-hindi)", "system-ui", "sans-serif"],
      },
    },
  },
  plugins: [],
};
export default config;
