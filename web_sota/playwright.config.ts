import { defineConfig } from "@playwright/test";

// The dev ports. Set others to run next to a dev stack that is already up.
const backendPort = Number(process.env.E2E_BACKEND_PORT ?? 10807);
const frontendPort = Number(process.env.E2E_FRONTEND_PORT ?? 10806);

export default defineConfig({
  testDir: "./e2e",
  timeout: 60000,
  retries: 1,
  use: {
    baseURL: `http://127.0.0.1:${frontendPort}`,
    headless: true,
    screenshot: "only-on-failure",
  },
  webServer: [
    {
      command: "uv run python run_server.py",
      cwd: "..",
      env: { MCP_PORT: String(backendPort), MCP_HOST: "127.0.0.1" },
      url: `http://127.0.0.1:${backendPort}/api/health`,
      timeout: 120000,
      reuseExistingServer: false,
    },
    {
      command: "npm run dev",
      env: {
        VITE_PORT: String(frontendPort),
        VITE_API_TARGET: `http://127.0.0.1:${backendPort}`,
        VITE_API_BASE: `http://127.0.0.1:${backendPort}`,
      },
      url: `http://127.0.0.1:${frontendPort}`,
      timeout: 60000,
      reuseExistingServer: false,
    },
  ],
});
