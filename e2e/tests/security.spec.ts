import { expect, test } from "@playwright/test";
import { login, uploadAndValidate } from "./helpers";

const PAYLOAD = `<img src=x onerror="window.__xss=1"><script>window.__xss=1</script>`;

// N-06 (XSS) : le texte saisi est affiché comme du texte, jamais interprété.
test("N06 XSS payload typed by the clinician is never executed", async ({ page }) => {
  let dialog = false;
  page.on("dialog", () => {
    dialog = true;
  });
  await login(page);
  await uploadAndValidate(page);
  await page.getByRole("textbox").fill(PAYLOAD);
  await page.getByRole("button", { name: "Save text" }).click();
  await expect(page.getByText("Text saved.")).toBeVisible();
  await page.reload();
  expect(await page.evaluate(() => (window as unknown as { __xss?: number }).__xss)).toBeUndefined();
  expect(dialog).toBe(false);
});

// N-05 (CSRF de base) : le jeton d'accès reste en mémoire ; aucun cookie ne porte la session de
// l'API, donc une requête inter-sites sans en-tête Authorization est refusée.
test("N05 API session is not carried by cookies", async ({ page, request }) => {
  await login(page);
  const cookies = await page.context().cookies();
  expect(cookies.filter((c) => c.name.toLowerCase().includes("access"))).toEqual([]);
  const forged = await request.get("/api/consultations", {
    headers: { Origin: "https://evil.example" },
  });
  expect(forged.status()).toBe(401);
  expect(forged.headers()["access-control-allow-origin"]).toBeUndefined();
});
