import { expect, test } from "@playwright/test";
import { login, uploadAndValidate } from "./helpers";

// Parcours complet avec l'utilisateur TOTP de test : connexion → Superbill → validation → texte →
// génération. Sans clé Gemini (pile de CI), la génération échoue avec un message sûr (N-11) ;
// avec une clé, le brouillon s'affiche. Dans les deux cas : aucune trace technique à l'écran.
test("E2E clinician journey with TOTP login, Superbill, text and generation", async ({ page }) => {
  await login(page);
  await uploadAndValidate(page);
  await page
    .getByRole("textbox")
    .fill("Patient reports a dry cough for two days. Chest examination is clear.");
  await page.getByRole("button", { name: "Save text" }).click();
  await expect(page.getByText("Text saved.")).toBeVisible();
  await page.getByRole("button", { name: "Generate draft" }).click();

  const draft = page.getByRole("region", { name: "Revue du document" });
  const failure = page.getByRole("alert");
  await expect(draft.or(failure)).toBeVisible({ timeout: 200_000 });
  if (await failure.isVisible()) {
    await expect(failure).toHaveText(/Document generation .*You can retry\./);
  } else {
    await expect(page.getByText(/DRAFT/i).first()).toBeVisible();
  }
  await expect(page.locator("body")).not.toContainText(/Traceback|Exception|stack/i);
});
