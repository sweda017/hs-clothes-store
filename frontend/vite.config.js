import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Dev: React on :5173 proxies /api and /media to Django on :8000.
// Build: output goes into backend/frontend_dist so Django can serve the whole site.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/api": "http://127.0.0.1:8000",
      "/media": "http://127.0.0.1:8000",
    },
  },
  build: { outDir: "../backend/frontend_dist", emptyOutDir: true },
  test: { environment: "jsdom", globals: true, setupFiles: "./src/test/setup.js" },
});
