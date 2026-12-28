import type { Config } from "tailwindcss";

/** A colour from globals.css, usable with an opacity such as bg-primary/10. */
const c = (name: string) => `rgb(var(--c-${name}) / <alpha-value>)`;

const config: Config = {
  darkMode: ["class"],
  content: [
    "./src/**/*.{js,ts,jsx,tsx,mdx}",
    "./app/**/*.{js,ts,jsx,tsx,mdx}",
    "./components/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      fontFamily: {
        sans: ["Space Grotesk Variable", "system-ui", "sans-serif"],
        mono: ["JetBrains Mono", "ui-monospace", "monospace"],
      },
      borderRadius: {
        lg: "var(--radius)",
        md: "calc(var(--radius) - 2px)",
        sm: "calc(var(--radius) - 4px)",
      },
      colors: {
        background: { DEFAULT: c("background"), card: c("card"), elevated: c("elevated") },
        foreground: { DEFAULT: c("foreground"), muted: c("muted") },
        primary: { DEFAULT: c("primary"), hover: c("primary-hover"), foreground: c("on-primary") },
        success: c("success"),
        warning: c("warning"),
        destructive: { DEFAULT: c("danger"), foreground: c("on-primary") },
        line: { DEFAULT: c("line"), strong: c("line-strong") },
        player: { a: c("player-a"), b: c("player-b"), c: c("series-3") },
        // Names the shadcn components use
        border: c("line"),
        input: c("line-strong"),
        ring: c("primary"),
        card: { DEFAULT: c("card"), foreground: c("foreground") },
        popover: { DEFAULT: c("elevated"), foreground: c("foreground") },
        secondary: { DEFAULT: c("elevated"), foreground: c("foreground") },
        muted: { DEFAULT: c("elevated"), foreground: c("muted") },
        accent: { DEFAULT: c("highlight"), foreground: c("foreground") },
      },
    },
  },
  plugins: [require("tailwindcss-animate")],
};

export default config;
