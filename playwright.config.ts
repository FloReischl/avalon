import { defineConfig, devices } from "./frontend/node_modules/@playwright/test";

export default defineConfig({
  testDir: "./tests/e2e",
  use: {
    baseURL: "http://192.168.178.60:5173",
    ...devices["Desktop Chrome"],
  },
  webServer: {
    command: "npm run dev --prefix frontend",
    url: "http://192.168.178.60:5173",
    reuseExistingServer: !process.env.CI,
  },
});
