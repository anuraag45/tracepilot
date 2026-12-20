import { expect, test } from "@playwright/test";
import { mkdir } from "node:fs/promises";
import path from "node:path";

test("replay flows through the worker to evidence and report", async ({page, request}) => {
  const screenshots = process.env.TRACEPILOT_SCREENSHOTS;
  if (screenshots) await mkdir(screenshots, {recursive: true});
  await page.goto("/");
  const caseRow = page.getByRole("row").filter({hasText: "Online Boutique"});
  await expect(caseRow).toBeVisible();
  if (screenshots) {
    await page.evaluate(() => document.fonts.ready.then(() => true));
    await page.screenshot({path: path.join(screenshots, "cases.png")});
  }
  await caseRow.getByRole("button", {name: "Investigate"}).click();
  await expect(page.getByRole("heading", {name: "Ranked services"})).toBeVisible({timeout: 25_000});
  await expect(page.getByRole("heading", {name: "Anomaly timeline"})).toBeVisible();
  await expect(page.getByRole("heading", {name: "Evidence", exact: true})).toBeVisible();
  await expect(page.getByRole("heading", {name: "Trace dependencies"})).toBeVisible();
  const report = page.getByRole("link", {name: "Download Markdown"});
  await expect(report).toBeVisible();
  const href = await report.getAttribute("href");
  const download = await request.get(href!);
  expect(download.ok()).toBeTruthy();
  expect(await download.text()).toContain("TracePilot incident report");
  if (screenshots) {
    await page.getByRole("button", {name: /checkoutservice/}).click();
    await page.mouse.move(0, 0);
    await page.evaluate(() => document.fonts.ready.then(() => true));
    await page.screenshot({path: path.join(screenshots, "investigation.png"), fullPage: true});
  }
  await page.getByRole("link", {name: "Benchmark"}).click();
  await expect(page.getByRole("heading", {name: "Deterministic development comparison"})).toBeVisible();
  await expect(page.getByRole("heading", {name: "Baseline availability"})).toBeVisible();
  if (screenshots) await page.screenshot({path: path.join(screenshots, "benchmark.png"), fullPage: true});
});

test("Sock Shop replay states trace availability", async ({page}) => {
  await page.goto("/");
  await page.getByRole("row").filter({hasText: "Sock Shop"})
    .getByRole("button", {name: "Investigate"}).click();
  await expect(page.getByText("No traces were recorded for this case.")).toBeVisible({timeout: 25_000});
});
