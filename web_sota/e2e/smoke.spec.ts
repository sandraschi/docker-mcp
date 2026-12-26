import { expect, test } from "@playwright/test";

// No Docker needed: a machine without an engine shows "Docker down", and that is a pass too.
test("the pages reach the backend", async ({ page, request }) => {
  const health = await request.get("/api/health");
  expect(health.status()).toBe(200);
  expect((await health.json()).service).toBe("docker-mcp");

  await page.goto("/");
  await expect(page.getByRole("link", { name: "Containers" }).first()).toBeVisible();
  await expect(page.getByTestId("connection-status")).toHaveText(/Online|Docker down/, {
    timeout: 30000,
  });
});

test("the tools page lists the tools", async ({ page }) => {
  await page.goto("/tools");
  await expect(page.getByText("manage_container").first()).toBeVisible({ timeout: 30000 });
});
