import { defineConfig, loadEnv } from "vite";
import { resolveApiBase } from "./src/services/apiBase.js";
import react from "@vitejs/plugin-react";

export default defineConfig(({ mode }) => ({
  plugins: [
    react(),
    {
      name: "preload-backend-health",
      apply: "build",
      transformIndexHtml() {
        const { VITE_API_URL } = loadEnv(mode, process.cwd(), "VITE_API_URL");
        const base = resolveApiBase(VITE_API_URL, process.env.VERCEL ? "yanashri.vercel.app" : "");
        if (!base.startsWith("https://")) return;
        // Start the same GET used by the status indicator before React loads.
        return [{
          tag: "link",
          attrs: { rel: "preload", href: base + "/api/health", as: "fetch", crossorigin: "anonymous" },
          injectTo: "head-prepend",
        }];
      },
    },
  ],
  server: {
    port: 5173,
    host: "127.0.0.1",
    proxy: {
      "/api": {
        target: "http://127.0.0.1:5000",
        changeOrigin: true,
      },
    },
  },
}));
