import { test, expect } from "@playwright/test";
import { SALARY_SCENARIO, SHORT_SCENARIO } from "./fixtures/scenarios";

test.describe("Home page", () => {
  test("page loads with hero", async ({ page }) => {
    await page.goto("/");
    await expect(page.getByRole("heading", { name: "Wraith" })).toBeVisible();
    await expect(page.getByRole("textbox")).toBeVisible();
  });

  test("example template populates textarea", async ({ page }) => {
    await page.goto("/");
    const textarea = page.getByRole("textbox");
    await expect(textarea).toHaveValue("");

    const firstExampleCard = page.getByText("Salary Negotiation").first();
    await firstExampleCard.click();

    await expect(textarea).toHaveValue(SALARY_SCENARIO);
  });

  test("empty submit shows error", async ({ page }) => {
    await page.goto("/");
    const textarea = page.getByRole("textbox");
    const analyzeBtn = page.getByRole("button", { name: "Analyze" });

    await expect(textarea).toHaveValue("");
    await expect(analyzeBtn).toBeDisabled();
  });

  test("short scenario keeps Analyze disabled", async ({ page }) => {
    await page.goto("/");
    const textarea = page.getByRole("textbox");
    await textarea.fill(SHORT_SCENARIO);
    await expect(page.getByRole("button", { name: "Analyze" })).toBeDisabled();
  });

  test("valid submit shows loading", async ({ page }) => {
    await page.goto("/");
    const textarea = page.getByRole("textbox");
    await textarea.fill(SALARY_SCENARIO);

    const analyzeBtn = page.getByRole("button", { name: "Analyze" });
    await analyzeBtn.click();

    await expect(page.getByRole("button", { name: "Analyzing…" })).toBeVisible();
  });
});
