import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import { fileURLToPath } from "node:url";

const BACKEND_TARGET = process.env.VITE_DEV_BACKEND_TARGET || "http://localhost:3000";
const WS_TARGET = BACKEND_TARGET.replace(/^http/, "ws");

// Dashboard polling routes live at the backend root, not under /api.
const BACKEND_ROOT_PROXY =
  "^/(metrics|snapshot|opportunities|campaigns|creatives|geo|alerts|risk|agents|runtime|prediction_errors|simulation|playbook|portfolio|capital_allocation|macro|causal|accounts|phase|bandit|cycle|runner|tiktok|health|ready|status|events|commerce)(/|$)";

export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: {
      "@": fileURLToPath(new URL("./src", import.meta.url)),
    },
  },
  build: {
    rolldownOptions: {
      output: {
        manualChunks(id) {
          if (!id.includes("node_modules")) return undefined;
          if (id.includes("recharts") || id.includes("d3-")) return "vendor-charts";
          if (id.includes("reactflow") || id.includes("@reactflow")) return "vendor-flow";
          if (id.includes("lucide-react")) return "vendor-ui";
          if (id.includes("posthog-js")) return "vendor-analytics";
          if (
            id.includes("/react/")
            || id.includes("\\react\\")
            || id.includes("react-dom")
            || id.includes("react-router")
            || id.includes("@tanstack/react-query")
          ) {
            return "vendor-react";
          }
          return undefined;
        },
      },
    },
  },
  server: {
    port: 5173,
    proxy: {
      [BACKEND_ROOT_PROXY]: {
        target: BACKEND_TARGET,
        changeOrigin: true,
        // Some app pages share a name with an API route: a page load gets the app, a fetch gets the API.
        bypass: (req) => (req.headers.accept?.includes("text/html") ? "/index.html" : undefined),
      },
      "/api": {
        target: BACKEND_TARGET,
        changeOrigin: true,
      },
      "/ws": {
        target: WS_TARGET,
        ws: true,
        changeOrigin: true,
      },
    },
  },
});
