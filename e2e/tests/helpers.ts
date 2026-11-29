import { createHmac } from "node:crypto";
import { expect, type Page } from "@playwright/test";

export const FIXTURE = new URL(
  "../../backend/tests/fixtures/superbills/annex_a_sample.pdf",
  import.meta.url,
).pathname.replace(/^\/([A-Za-z]:)/, "$1");

// TOTP RFC 6238 (SHA-1, 6 chiffres, 30 s) sur le secret brut du realm importé.
export function totp(secret: string, now = Date.now()): string {
  const counter = Buffer.alloc(8);
  counter.writeBigUInt64BE(BigInt(Math.floor(now / 30_000)));
  const digest = createHmac("sha1", Buffer.from(secret)).update(counter).digest();
  const offset = digest[digest.length - 1] & 0x0f;
  const value = (digest.readUInt32BE(offset) & 0x7fffffff) % 1_000_000;
  return String(value).padStart(6, "0");
}

let lastStep = -1;

// Keycloak refuse un code TOTP déjà utilisé : on attend la fenêtre de 30 s suivante si besoin.
async function freshTotp(page: Page, secret: string): Promise<string> {
  const step = () => Math.floor(Date.now() / 30_000);
  while (step() === lastStep) {
    await page.waitForTimeout(1_000);
  }
  lastStep = step();
  return totp(secret);
}

export async function login(page: Page): Promise<void> {
  const password = process.env.KC_TEST_USER_PASSWORD ?? "change-me-test-user";
  const secret = process.env.KC_TEST_USER_TOTP_SECRET ?? "ChangeMeTotpSecret01";
  await page.goto("/");
  await page.locator("#username").fill("clinicien-test");
  await page.locator("#password").fill(password);
  await page.locator("#kc-login").click();
  await page.locator("#otp").fill(await freshTotp(page, secret));
  await page.locator("#kc-login").click();
  await expect(page.getByRole("heading", { name: "Mes consultations" })).toBeVisible({
    timeout: 30_000,
  });
}

export async function uploadAndValidate(page: Page): Promise<void> {
  await page.getByRole("button", { name: "+ Nouvelle consultation" }).click();
  await page.getByLabel("Fichier Superbill").setInputFiles(FIXTURE);
  await page.getByRole("button", { name: "Envoyer" }).click();
  await expect(page.getByRole("heading", { name: "Vérification des données" })).toBeVisible();
  await page.getByRole("button", { name: "Valider les données" }).click();
  await expect(page.getByRole("status").filter({ hasText: /valid/i }).first()).toBeVisible();
  await page.getByRole("button", { name: "Retour à mes consultations" }).click();
  await page.getByRole("button", { name: "Ouvrir" }).first().click();
  await expect(page.getByRole("heading", { name: "Text and document type" })).toBeVisible();
}
