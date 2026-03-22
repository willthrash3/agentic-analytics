import fs from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { chromium } from "playwright";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const repoRoot = path.resolve(__dirname, "..", "..");
const artifactsDir = path.join(repoRoot, "artifacts", "demo_video");
const rawDir = path.join(artifactsDir, "raw");
const baseUrl = process.env.DEMO_BASE_URL || "http://127.0.0.1:8000";
const viewport = { width: 1600, height: 900 };

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

async function api(pathname, options = {}) {
  const response = await fetch(`${baseUrl}${pathname}`, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!response.ok) {
    const text = await response.text();
    throw new Error(`${pathname} failed with ${response.status}: ${text}`);
  }
  const contentType = response.headers.get("content-type") || "";
  return contentType.includes("application/json") ? response.json() : response.text();
}

async function assertDemoApi() {
  const payload = await api("/api/dashboard");
  if (!Array.isArray(payload.insights) || !("action_history" in payload)) {
    throw new Error(`Base URL ${baseUrl} did not return the Watchtower dashboard payload.`);
  }
}

async function waitForDashboard(predicate, label, timeoutMs = 420000) {
  const startedAt = Date.now();
  while (Date.now() - startedAt < timeoutMs) {
    try {
      const payload = await api("/api/dashboard");
      if (predicate(payload)) {
        return payload;
      }
    } catch {
      // The app can be busy while dbt rebuilds the mart.
    }
    await sleep(5000);
  }
  throw new Error(`Timed out while waiting for ${label}`);
}

async function resetDemo() {
  console.log("Resetting demo state...");
  await api("/api/reset", { method: "POST" });
  await waitForDashboard((payload) => (payload.insights || []).length >= 4, "reset insights");
}

async function injectFutureWeek() {
  console.log("Injecting future week...");
  await api("/api/inject", {
    method: "POST",
    body: JSON.stringify({ days: 7, apply_approved_actions: true }),
  });
  await waitForDashboard(
    (payload) => (payload.action_history || []).some((item) => item.approval_status === "implemented" && item.observed_impact_value !== null),
    "implemented action outcome",
  );
}

async function recordSegment(name, performer) {
  await fs.mkdir(rawDir, { recursive: true });
  const browser = await chromium.launch({ headless: true });
  const context = await browser.newContext({
    viewport,
    colorScheme: "light",
    recordVideo: { dir: rawDir, size: viewport },
  });
  const page = await context.newPage();
  const video = page.video();

  try {
    await page.goto(`${baseUrl}/`, { waitUntil: "networkidle" });
    await page.waitForSelector(".insight-card");
    await performer(page);
  } finally {
    await context.close();
    const recordedPath = await video.path();
    const finalPath = path.join(rawDir, `${name}.webm`);
    await fs.copyFile(recordedPath, finalPath);
    await browser.close();
  }
}

async function selectSupportInsight(page) {
  const insight = page
    .locator(".insight-card")
    .filter({ hasText: "Support Tickets" })
    .filter({ hasText: "2026-03-05" })
    .first();
  await insight.click();
}

async function recordIntro(page) {
  await sleep(3500);
  await selectSupportInsight(page);
  await sleep(4000);
  await page.mouse.wheel(0, 360);
  await sleep(3500);
  await page.mouse.wheel(0, 520);
  await sleep(3500);
  const approveButton = page.locator('button[data-action="approve"]').first();
  await approveButton.scrollIntoViewIfNeeded();
  await sleep(1200);
  await approveButton.click();
  await sleep(4500);
  await page.mouse.wheel(0, 320);
  await sleep(5000);
}

async function recordOutcomes(page) {
  await sleep(2500);
  await selectSupportInsight(page);
  await sleep(3500);
  await page.mouse.wheel(0, 720);
  await sleep(4500);
  await page.mouse.wheel(0, 360);
  await sleep(4500);
  await page.locator("#effectiveness-box").scrollIntoViewIfNeeded();
  await sleep(7000);
}

async function main() {
  await assertDemoApi();
  await resetDemo();
  await recordSegment("intro", recordIntro);
  await injectFutureWeek();
  await recordSegment("outcomes", recordOutcomes);
  console.log(`Recorded demo segments to ${rawDir}`);
}

main().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
