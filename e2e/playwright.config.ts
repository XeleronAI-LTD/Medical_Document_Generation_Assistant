import { defineConfig } from "@playwright/test";

// Pile Docker Compose démarrée (certificat Caddy interne). Utilisateur TOTP de test du realm importé.
export default defineConfig({
  testDir: "./tests",
  timeout: 240_000,
  workers: 1,
  reporter: [["list"]],
  use: {
    baseURL: process.env.BASE_URL ?? "https://localhost",
    ignoreHTTPSErrors: true,
  },
});
