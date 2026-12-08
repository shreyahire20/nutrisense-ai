import { defineConfig } from "vitest/config";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  server: { port: 5173 },
  test: {
    environment: "jsdom",
    globals: true,
    setupFiles: ["./src/setupTests.ts"],
    // The design-system tests read stylesheets with `?raw` (specs/NUTRI-18.md AC-1, AC-2).
    css: true,
  },
});
