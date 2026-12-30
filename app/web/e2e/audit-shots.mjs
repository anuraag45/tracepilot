// Captures every screen and state at 375, 768 and 1440 px.
// Generate the replay first: make static-replay. Usage: node e2e/audit-shots.mjs <out-dir> [web-url]  (needs API, worker and web running; LLM_PROVIDER=none is fine)
// Loading, empty, running and failed states are produced by intercepting /backend responses in the browser.
import { chromium } from "@playwright/test";
import { mkdir } from "node:fs/promises";
import { fileURLToPath } from "node:url";
import path from "node:path";

const out = process.argv[2];
const base = process.argv[3] ?? "http://localhost:3000";
const widths = [375, 768, 1440];
const replay = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../../dist/tracepilot-replay/index.html");
if (!out) throw new Error("usage: audit-shots.mjs <out-dir> [web-url]");
await mkdir(out, { recursive: true });

const zip = (bytes) => ({ name: "broken.zip", mimeType: "application/zip", buffer: Buffer.from(bytes) });
const json = (route, status, body) => route.fulfill({ status, contentType: "application/json", body: JSON.stringify(body) });
const baseCase = { id: "c", name: "Audit case", system: "Online Boutique", source: "benchmark", fault: null, modality: ["metrics"], injection: 0 };

async function jsonOf(url, init) {
  const response = await fetch(url, { ...init, headers: { Origin: base, ...init?.headers } });
  return response.json();
}
const cases = await jsonOf(`${base}/backend/cases`);
const boutique = cases.find((row) => row.name.includes("Boutique"));
const sock = cases.find((row) => row.name.includes("Sock"));
async function complete(caseId) {
  const job = await jsonOf(`${base}/backend/cases/${caseId}/investigate`, { method: "POST" });
  for (let i = 0; i < 60; i++) {
    const row = await jsonOf(`${base}/backend/investigations/${job.id}`);
    if (row.state === "completed") return job.id;
    await new Promise((resolve) => setTimeout(resolve, 1000));
  }
  throw new Error("investigation did not finish");
}
const boutiqueRun = await complete(boutique.id);
const sockRun = await complete(sock.id);

const browser = await chromium.launch();
const overflow = [];
async function shot(page, name, width, options = {}) {
  await page.evaluate(() => document.fonts.ready.then(() => true));
  await page.mouse.move(0, 0);
  const wide = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth);
  if (wide > 0) overflow.push(`${name}-${width}: ${wide}px`);
  await page.screenshot({ path: path.join(out, `${name}-${width}.png`), fullPage: true, ...options });
}

for (const width of widths) {
  const context = await browser.newContext({ viewport: { width, height: width === 1440 ? 1000 : 900 } });
  const page = await context.newPage();
  page.setDefaultTimeout(15000);
  const open = async (url) => { await page.goto(base + url); await page.waitForLoadState("networkidle"); };

  await open("/");
  await page.getByRole("row").filter({ hasText: "Online Boutique" }).waitFor();
  await shot(page, "cases", width);
  await page.getByLabel("Filter cases").fill("zzz");
  await shot(page, "cases-filter-empty", width);
  await page.getByLabel("Filter cases").fill("");
  await page.keyboard.press("Tab");
  await shot(page, "cases-keyboard-focus", width);

  // upload form with an error
  await page.locator('input[type=file]').setInputFiles(zip("not a zip"));
  await page.getByRole("alert").waitFor();
  await shot(page, "upload-error", width);

  // empty library, load failure, slow load
  await page.route("**/backend/cases", (route) => route.request().method() === "GET" ? json(route, 200, []) : route.continue());
  await open("/");
  await shot(page, "cases-empty", width);
  await page.unroute("**/backend/cases");
  await page.route("**/backend/cases", (route) => json(route, 500, { error: { code: "internal_error" } }));
  await open("/");
  await shot(page, "cases-error", width);
  await page.unroute("**/backend/cases");
  await page.route("**/backend/cases", async (route) => { await new Promise((r) => setTimeout(r, 4000)); await route.continue(); });
  await page.goto(base + "/");
  await page.getByText("Loading cases").first().waitFor();
  await shot(page, "cases-loading", width);
  await page.unrouteAll({ behavior: "ignoreErrors" });

  // investigation states
  const state = (value, extra = {}) => ({ id: "x", state: value, case: baseCase, mode: null, fallback: null, report_ready: false,
    timeline: null, topology: null, ranking: [], evidence: [], ...extra });
  for (const [name, body] of [["running", state("running")], ["queued", state("queued")], ["failed", state("failed")],
    ["failed-unrankable", state("failed", { fallback: "no_rankable_metrics" })]]) {
    await page.route("**/backend/investigations/x", (route) => json(route, 200, body));
    await open("/investigations/x");
    await page.locator(".hero h1").waitFor();
    await shot(page, `investigation-${name}`, width);
    await page.unroute("**/backend/investigations/x");
  }
  await open("/investigations/does-not-exist");
  await shot(page, "investigation-not-found", width);

  await open(`/investigations/${boutiqueRun}`);
  await page.getByRole("heading", { name: "Ranked services" }).waitFor();
  await shot(page, "investigation-complete", width);
  await page.getByRole("button", { name: /checkoutservice/ }).click();
  await shot(page, "investigation-evidence-selected", width);
  await open(`/investigations/${sockRun}`);
  await page.getByRole("heading", { name: "Ranked services" }).waitFor();
  await shot(page, "investigation-no-traces", width);

  await open("/benchmark");
  await page.getByRole("heading", { name: "Baseline availability" }).waitFor();
  await shot(page, "benchmark", width);
  await page.route("**/backend/benchmark/results", (route) => json(route, 500, { error: { code: "internal_error" } }));
  await open("/benchmark");
  await shot(page, "benchmark-error", width);
  await page.unroute("**/backend/benchmark/results");

  await open("/no-such-page");
  await shot(page, "not-found", width);

  await page.goto("file://" + replay);
  await page.waitForLoadState("networkidle");
  await shot(page, "static-replay", width);
  await page.locator("button").nth(1).click();
  await shot(page, "static-replay-evidence-selected", width);
  await context.close();
}
await browser.close();
console.log(overflow.length ? `horizontal overflow:\n${overflow.join("\n")}` : "no horizontal overflow");
