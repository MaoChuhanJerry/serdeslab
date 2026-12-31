import { createServer } from "node:http";
import { existsSync } from "node:fs";
import { readFile, writeFile } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { chromium } from "playwright-core";

const here = path.dirname(fileURLToPath(import.meta.url));
const docs = path.resolve(here, "..", "docs");

const browserCandidates = [
  process.env.CHROME_PATH,
  "C:/Program Files/Google/Chrome/Application/chrome.exe",
  "C:/Program Files (x86)/Google/Chrome/Application/chrome.exe",
  "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
  "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
  "/usr/bin/google-chrome",
  "/usr/bin/chromium",
].filter(Boolean);
const executablePath = browserCandidates.find((candidate) => existsSync(candidate));
if (!executablePath) {
  console.error("No Chrome/Chromium found. Set CHROME_PATH and run again.");
  process.exit(1);
}

const mime = {
  ".html": "text/html; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".js": "text/javascript; charset=utf-8",
  ".json": "application/json; charset=utf-8",
  ".svg": "image/svg+xml",
  ".png": "image/png",
  ".webp": "image/webp",
  ".ttf": "font/ttf",
  ".csv": "text/csv; charset=utf-8",
};

const server = createServer(async (request, response) => {
  try {
    const url = new URL(request.url, "http://127.0.0.1");
    let relative = decodeURIComponent(url.pathname);
    if (relative === "/") relative = "/index.html";
    const target = path.resolve(docs, "." + relative);
    if (!target.startsWith(docs + path.sep) && target !== docs) {
      response.writeHead(403);
      response.end("forbidden");
      return;
    }
    const body = await readFile(target);
    response.writeHead(200, {
      "Content-Type": mime[path.extname(target)] || "application/octet-stream",
      "Cache-Control": "no-store",
    });
    response.end(body);
  } catch {
    response.writeHead(404, { "Content-Type": "text/plain" });
    response.end("not found");
  }
});
await new Promise((resolve) => server.listen(0, "127.0.0.1", resolve));
const baseUrl = `http://127.0.0.1:${server.address().port}/`;

const browser = await chromium.launch({
  headless: true,
  executablePath,
  args: [
    "--no-sandbox",
    "--enable-webgl",
    "--ignore-gpu-blocklist",
    "--use-gl=angle",
    "--use-angle=swiftshader",
    "--enable-unsafe-swiftshader",
    "--disable-gpu-sandbox",
  ],
});
const context = await browser.newContext({
  viewport: { width: 1440, height: 1000 },
  deviceScaleFactor: 2,
  reducedMotion: "reduce",
});
const page = await context.newPage();
const consoleErrors = [];
page.on("console", (message) => {
  if (message.type() === "error") consoleErrors.push(message.text());
});
page.on("pageerror", (error) => consoleErrors.push(`pageerror: ${error.message}`));

await page.goto(baseUrl, { waitUntil: "networkidle" });
await page.waitForSelector('.design__plot[data-state="ready"]', { timeout: 30000 });
await page.evaluate(async () => {
  if (document.fonts && document.fonts.ready) await document.fonts.ready;
});
await page.locator("#design-map").scrollIntoViewIfNeeded();
await page.waitForTimeout(500);

const canvas = page.locator("#design-map");
const canvasBox = await canvas.boundingBox();
const png = await canvas.screenshot();
await writeFile(path.join(docs, "images", "design_pam4.png"), png);
console.log(`Wrote docs/images/design_pam4.png (${canvasBox.width} x ${canvasBox.height} CSS)`);

// The mobile fallback is captured at 390px, where cell annotations are hidden.
await page.setViewportSize({ width: 390, height: 844 });
await page.waitForTimeout(600);
await canvas.scrollIntoViewIfNeeded();
await page.waitForTimeout(300);
const mobileBox = await canvas.boundingBox();
const mobilePng = await canvas.screenshot();
await writeFile(path.join(docs, "images", "design_pam4_mobile.png"), mobilePng);
console.log(
  `Wrote docs/images/design_pam4_mobile.png (${mobileBox.width} x ${mobileBox.height} CSS)`
);

console.log(
  consoleErrors.length
    ? `Console/page errors:\n${consoleErrors.join("\n")}`
    : "No console or page errors."
);
if (consoleErrors.length) process.exitCode = 1;

await browser.close();
server.close();
