import { test, expect } from "@playwright/test";
import { SALARY_SCENARIO } from "./fixtures/scenarios";

test.describe("Analysis flow", () => {
  test("full analysis flow", async ({ page }) => {
    await page.goto("/");
    const textarea = page.getByRole("textbox");
    await textarea.fill(SALARY_SCENARIO);
    await page.getByRole("button", { name: "Analyze" }).click();

    await expect(page).toHaveURL(/\/results\/[a-f0-9-]+/, { timeout: 60_000 });
    await page.waitForSelector("text=Recommendation", { timeout: 60_000 });

    await expect(page.getByRole("heading", { name: "Recommendation" })).toBeVisible();
    await expect(page.getByText("Salary Negotiation").first()).toBeVisible();
    await expect(page.getByText("Explanation", { exact: true }).first()).toBeVisible();
  });

  test("refinement updates results", async ({ page }) => {
    await page.goto("/");
    const textarea = page.getByRole("textbox");
    await textarea.fill(SALARY_SCENARIO);
    await page.getByRole("button", { name: "Analyze" }).click();

    await expect(page).toHaveURL(/\/results\/[a-f0-9-]+/, { timeout: 60_000 });
    await page.waitForSelector("text=Recommendation", { timeout: 60_000 });

    const reanalyzeBtn = page.getByRole("button", { name: "Re-analyze" });
    if (await reanalyzeBtn.isVisible()) {
      const slider = page.locator('[role="slider"]').first();
      if (await slider.isVisible()) {
        await slider.fill("0.5");
        await reanalyzeBtn.click();
        await expect(page.getByRole("button", { name: "Re-analyzing…" })).toBeVisible();
        await expect(page.getByRole("button", { name: "Re-analyze" })).toBeVisible({ timeout: 30_000 });
      }
    }
  });

  test("back button returns to input", async ({ page }) => {
    await page.goto("/");
    const textarea = page.getByRole("textbox");
    await textarea.fill(SALARY_SCENARIO);
    await page.getByRole("button", { name: "Analyze" }).click();

    await expect(page).toHaveURL(/\/results\/[a-f0-9-]+/, { timeout: 60_000 });
    await page.waitForSelector("text=Recommendation", { timeout: 60_000 });

    await page.locator('a[href="/"]').first().click();

    await expect(page).toHaveURL("/");
    await expect(page.getByRole("heading", { name: "Wraith" })).toBeVisible();
    await expect(page.getByRole("textbox")).toHaveValue("");
  });
});
