import { test, expect } from "@playwright/test";
import { SALARY_SCENARIO } from "./fixtures/scenarios";

test.describe("Export page", () => {
  test("export page loads", async ({ page }) => {
    await page.goto("/");
    const textarea = page.getByRole("textbox");
    await textarea.fill(SALARY_SCENARIO);
    await page.getByRole("button", { name: "Analyze" }).click();

    await expect(page).toHaveURL(/\/results\/[a-f0-9-]+/, { timeout: 60_000 });
    await page.waitForSelector("text=Recommendation", { timeout: 60_000 });

    await page.locator('a[href*="/export/"]').first().click();

    await expect(page).toHaveURL(/\/export\/[a-f0-9-]+/);
    await expect(page.getByText("Export options")).toBeVisible({ timeout: 15_000 });

    await expect(page.getByRole("heading", { name: "PDF" })).toBeVisible();
    await expect(page.getByRole("heading", { name: "JSON" })).toBeVisible();
    await expect(page.getByRole("heading", { name: "Markdown" })).toBeVisible();
    await expect(page.getByRole("heading", { name: "Share" })).toBeVisible();
  });

  test("JSON download works", async ({ page }) => {
    await page.goto("/");
    const textarea = page.getByRole("textbox");
    await textarea.fill(SALARY_SCENARIO);
    await page.getByRole("button", { name: "Analyze" }).click();

    await expect(page).toHaveURL(/\/results\/[a-f0-9-]+/, { timeout: 60_000 });
    await page.waitForSelector("text=Recommendation", { timeout: 60_000 });

    await page.locator('a[href*="/export/"]').first().click();
    await expect(page).toHaveURL(/\/export\/[a-f0-9-]+/);
    await expect(page.getByText("Export options")).toBeVisible({ timeout: 15_000 });

    const jsonCard = page.locator("div").filter({ has: page.getByRole("heading", { name: "JSON" }) });
    const downloadPromise = page.waitForEvent("download", { timeout: 10_000 });
    await jsonCard.getByRole("button", { name: "Download" }).click();
    const download = await downloadPromise;
    expect(download.suggestedFilename()).toMatch(/wraith-analysis-.+\.json/);
  });

  test("copy share link", async ({ page }) => {
    await page.goto("/");
    const textarea = page.getByRole("textbox");
    await textarea.fill(SALARY_SCENARIO);
    await page.getByRole("button", { name: "Analyze" }).click();

    await expect(page).toHaveURL(/\/results\/[a-f0-9-]+/, { timeout: 60_000 });
    await page.waitForSelector("text=Recommendation", { timeout: 60_000 });

    await page.locator('a[href*="/export/"]').first().click();
    await expect(page).toHaveURL(/\/export\/[a-f0-9-]+/);
    await expect(page.getByText("Export options")).toBeVisible({ timeout: 15_000 });

    const shareCard = page.locator("div").filter({ has: page.getByRole("heading", { name: "Share" }) });
    await shareCard.getByRole("button", { name: "Download" }).click();
    await expect(page.getByRole("dialog").getByText("Share analysis")).toBeVisible();

    const copyButton = page.getByRole("dialog").getByRole("button").filter({ has: page.locator("svg") });
    await copyButton.click();

    await expect(page.getByRole("dialog").locator(".text-success")).toBeVisible({ timeout: 3000 });
  });
});
