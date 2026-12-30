import assert from "node:assert/strict";
import { existsSync } from "node:fs";
import { readFile } from "node:fs/promises";
import { createServer } from "node:http";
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
  "/Applications/Chromium.app/Contents/MacOS/Chromium",
  "/usr/bin/google-chrome",
  "/usr/bin/chromium",
  "/usr/bin/chromium-browser",
].filter(Boolean);

const executablePath = browserCandidates.find((candidate) => existsSync(candidate));
if (!executablePath) {
  console.error("No Chrome/Chromium found. Set CHROME_PATH to a browser executable and run again.");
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
  ".txt": "text/plain; charset=utf-8",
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
  } catch (error) {
    response.writeHead(404);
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

let checks = 0;
const check = (condition, message) => {
  checks += 1;
  assert.ok(condition, message);
};

async function preparePage(context) {
  const page = await context.newPage();
  const errors = [];
  const requests = [];
  page.on("request", (request) => requests.push(request.url()));
  page.on("console", (message) => {
    if (message.type() === "error") errors.push(message.text());
  });
  page.on("pageerror", (error) => errors.push(`pageerror: ${error.message}`));
  await page.goto(baseUrl, { waitUntil: "load" });
  await page.waitForSelector('#bench[data-state="ready"]', { timeout: 30000 });
  await page.evaluate(() => document.fonts.ready);
  await page.waitForTimeout(1900);
  return { page, errors, requests };
}

try {
  const context = await browser.newContext({
    viewport: { width: 1440, height: 900 },
    deviceScaleFactor: 1,
  });
  await context.grantPermissions(["clipboard-read", "clipboard-write"], { origin: baseUrl });
  const { page, errors, requests } = await preparePage(context);

  const initial = await page.evaluate(() => ({
    heading: document.querySelector("h1")?.textContent,
    state: document.querySelector("#bench")?.dataset.state,
    ser: document.querySelector("#ser-here")?.textContent,
    measured: document.querySelector("#measured-ser")?.textContent,
    eyeWidth: document.querySelector("#eye-width")?.textContent,
    sliderDisabled: document.querySelector("#offset")?.disabled,
    hero: [
      document.querySelector("#hero-eye")?.width,
      document.querySelector("#hero-eye")?.height,
    ],
    labEye: [
      document.querySelector("#lab-eye")?.width,
      document.querySelector("#lab-eye")?.height,
    ],
    fallback: getComputedStyle(document.querySelector(".chart-shell--hero .chart-fallback")).visibility,
    skyCanvases: document.querySelectorAll("#sky canvas").length,
  }));
  check(initial.heading === "SerDesLab", "hero title is missing");
  check(initial.state === "ready", "lab data did not load");
  check(initial.ser !== "—" && initial.measured === "0", "initial SER readout is wrong");
  check(initial.eyeWidth === "0.087 UI", "initial eye width is wrong");
  check(initial.sliderDisabled === false, "sampling slider stayed disabled");
  check(initial.hero[0] > 0 && initial.hero[1] > 0, "hero canvas has no dimensions");
  check(initial.labEye[0] > 0 && initial.labEye[1] > 0, "lab canvas has no dimensions");
  check(initial.fallback === "hidden", "fallback image is still visible after JS init");
  check(initial.skyCanvases > 0, "GalaxyJS did not create a canvas");

  const accessibility = await page.evaluate(() => {
    const ids = Array.from(document.querySelectorAll("[id]"), (element) => element.id);
    const range = document.querySelector("#offset");
    const describedBy = document.getElementById(range.getAttribute("aria-describedby"));
    const skip = document.querySelector(".skip-link");
    return {
      lang: document.documentElement.lang,
      duplicateIds: ids.filter((id, index) => ids.indexOf(id) !== index),
      imagesWithoutAlt: Array.from(document.images).filter(
        (image) => !image.getAttribute("alt") || !image.getAttribute("alt").trim()
      ).length,
      buttonsWithoutName: Array.from(document.querySelectorAll("button")).filter(
        (button) => !button.textContent.trim() && !button.getAttribute("aria-label")
      ).length,
      radiosWithoutLabel: Array.from(document.querySelectorAll('input[type="radio"]')).filter(
        (radio) => !radio.labels || radio.labels.length === 0
      ).length,
      rangeLabels: range.labels ? range.labels.length : 0,
      describedBy: Boolean(describedBy && describedBy.textContent.trim()),
      skipTarget: Boolean(skip && document.querySelector(skip.getAttribute("href"))),
      skipVisible: Boolean(
        skip &&
          (() => {
            const rect = skip.getBoundingClientRect();
            return rect.bottom > 0 && rect.top < window.innerHeight;
          })()
      ),
    };
  });
  check(accessibility.lang === "en", "html lang is missing");
  check(accessibility.duplicateIds.length === 0, "duplicate element ids");
  check(accessibility.imagesWithoutAlt === 0, "an image has no alt text");
  check(accessibility.buttonsWithoutName === 0, "a button has no accessible name");
  check(accessibility.radiosWithoutLabel === 0, "a stage radio has no label");
  check(accessibility.rangeLabels === 1, "the sampling slider is not labeled");
  check(accessibility.describedBy, "the slider description is missing");
  check(accessibility.skipTarget, "the skip link target is missing");
  check(!accessibility.skipVisible, "the skip link is visible before focus");

  await page.evaluate(() => document.querySelector(".skip-link").focus());
  await page.waitForTimeout(240);
  const skipFocused = await page.evaluate(() => {
    const skip = document.querySelector(".skip-link");
    const rect = skip.getBoundingClientRect();
    const visible = rect.bottom > 0 && rect.top < window.innerHeight;
    skip.blur();
    return visible;
  });
  check(skipFocused, "the skip link does not appear on focus");

  const offsiteRequests = requests.filter((url) => !url.startsWith(baseUrl));
  check(offsiteRequests.length === 0, `third-party requests: ${offsiteRequests.join(" | ")}`);

  const eyeSignature = () =>
    page.evaluate(() => {
      const canvas = document.querySelector("#lab-eye");
      const context2d = canvas.getContext("2d");
      const data = context2d.getImageData(0, 0, canvas.width, canvas.height).data;
      let sum = 0;
      for (let index = 0; index < data.length; index += 1009) {
        sum = (sum + data[index] * ((index % 97) + 1)) % 1000000007;
      }
      return sum;
    });
  const eqSignature = await eyeSignature();

  await page.locator('label[data-stage="raw"]').click();
  await page.waitForTimeout(250);
  const rawState = await page.evaluate(() => ({
    active: document.querySelector(".stage.is-active")?.dataset.stage,
    checked: document.querySelector('input[name="stage"]:checked')?.value,
    measured: document.querySelector("#measured-ser")?.textContent,
    eyeWidth: document.querySelector("#eye-width")?.textContent,
    ser: document.querySelector("#ser-here")?.textContent,
    aria: document.querySelector("#lab-eye")?.getAttribute("aria-label"),
    bathAria: document.querySelector("#lab-bath")?.getAttribute("aria-label"),
    legendCount: document.querySelectorAll(".chart-legend__item").length,
    legendActive: document.querySelector(".chart-legend__item.is-active")?.dataset.stage,
  }));
  const rawSignature = await eyeSignature();
  check(rawState.active === "raw", "raw stage did not become active");
  check(rawState.checked === "raw", "raw radio is not checked");
  check(rawState.measured === "6.63e-2", "raw measured SER is wrong");
  check(rawState.eyeWidth === "0.000 UI", "raw eye width is wrong");
  check(rawState.aria.includes("raw channel"), "eye aria-label did not update");
  check(rawState.bathAria.includes("raw channel"), "bathtub aria-label did not update");
  check(rawState.legendCount === 3, "bathtub legend does not list the three stages");
  check(rawState.legendActive === "raw", "bathtub legend did not follow the stage");
  check(rawSignature !== eqSignature, "eye plot did not redraw for the raw stage");

  await page.locator("#offset").evaluate((element) => {
    element.value = "0.25";
    element.dispatchEvent(new Event("input", { bubbles: true }));
  });
  await page.waitForTimeout(150);
  const offsetState = await page.evaluate(() => ({
    offset: document.querySelector("#offset-out")?.textContent,
    ser: document.querySelector("#ser-here")?.textContent,
    valueText: document.querySelector("#offset")?.getAttribute("aria-valuetext"),
  }));
  check(offsetState.offset === "+0.250 UI", "offset readout did not update");
  check(offsetState.ser !== "—", "SER at the offset is empty");
  check(offsetState.valueText.includes("0.250 UI"), "slider aria-valuetext did not update");
  check(offsetState.valueText.includes("Gaussian-fit SER"), "slider aria-valuetext does not name the fit");

  await page.locator("#center-clock").click();
  await page.waitForTimeout(150);
  check(
    (await page.evaluate(() => document.querySelector("#offset-out")?.textContent)) === "+0.000 UI",
    "center button did not reset the sampling offset"
  );

  await page.locator('label[data-stage="eq"]').click();
  await page.waitForTimeout(200);
  check(
    (await page.evaluate(() => document.querySelector(".stage.is-active")?.dataset.stage)) === "eq",
    "equalized stage did not become active"
  );

  await page.locator(".field__plot").scrollIntoViewIfNeeded();
  await page.waitForSelector('.field__plot[data-state="ready"]', { timeout: 10000 });
  await page.waitForTimeout(250);
  const fieldState = await page.evaluate(() => {
    const canvas = document.querySelector("#field-map");
    const fallback = document.querySelector(".field__plot .chart-fallback");
    const context2d = canvas.getContext("2d");
    const data = context2d.getImageData(0, 0, canvas.width, canvas.height).data;
    let sum = 0;
    for (let index = 0; index < data.length; index += 4093) {
      sum = (sum + data[index] * ((index % 89) + 1)) % 1000000007;
    }
    const readout = document.querySelector("#field-readout");
    const details = document.querySelector("#field-data");
    return {
      width: canvas.width,
      height: canvas.height,
      sum,
      fallback: getComputedStyle(fallback).visibility,
      readoutHidden: readout.hidden,
      readout: readout.textContent,
      detailsHidden: details.hidden,
      tableRows: document.querySelectorAll("#field-table tbody tr").length,
      tableHeaders: document.querySelectorAll("#field-table thead th").length,
    };
  });
  check(fieldState.width > 0 && fieldState.height > 0, "field canvas has no dimensions");
  check(fieldState.fallback === "hidden", "field fallback should be hidden when the live plate is ready");
  check(fieldState.sum > 0, "field heat map did not draw");
  check(!fieldState.readoutHidden, "field readout should be visible when the map is ready");
  check(fieldState.readout.includes("Point at a cell"), "field readout prompt is missing");
  check(!fieldState.detailsHidden, "field values table should be available when the map is ready");
  check(fieldState.tableRows === 20, "field values table does not have 20 rows");
  check(fieldState.tableHeaders === 3, "field values table does not have three columns");
  const fieldReadoutHover = await page.evaluate(() => {
    const canvas = document.querySelector("#field-map");
    const rect = canvas.getBoundingClientRect();
    canvas.dispatchEvent(
      new PointerEvent("pointermove", {
        bubbles: true,
        pointerType: "mouse",
        clientX: rect.left + rect.width * 0.5,
        clientY: rect.top + rect.height * 0.5,
      })
    );
    return document.querySelector("#field-readout").textContent;
  });
  check(
    fieldReadoutHover.includes("Channel BW") &&
      fieldReadoutHover.includes("SNR") &&
      fieldReadoutHover.includes("Gaussian-fit SER"),
    "field readout did not follow the pointer"
  );

  await page.evaluate(() => window.scrollTo(0, 0));
  await page.waitForTimeout(300);
  const copyStatus = await page.evaluate(async () => {
    document.querySelector("#copy-command").click();
    await new Promise((resolve) => setTimeout(resolve, 400));
    return document.querySelector("#copy-status")?.textContent;
  });
  check(copyStatus === "Copied", "copy button did not confirm the copy");

  for (const width of [1024, 768, 390]) {
    await page.setViewportSize({ width, height: width === 390 ? 844 : 900 });
    await page.evaluate(() => window.scrollTo(0, 0));
    await page.waitForTimeout(700);
    const layout = await page.evaluate(() => {
      const controls = document.querySelector(".bench__controls").getBoundingClientRect();
      const stageList = document.querySelector(".stages").getBoundingClientRect();
      const clock = document.querySelector(".clock").getBoundingClientRect();
      const targetHeights = Array.from(
        document.querySelectorAll(".stage, #offset, #center-clock, #copy-command"),
        (element) => Math.round(element.getBoundingClientRect().height)
      );
      return {
        scrollWidth: document.documentElement.scrollWidth,
        viewport: window.innerWidth,
        charts: Array.from(document.querySelectorAll(".bench .chart-shell")).map(
          (element) => Math.round(element.getBoundingClientRect().height)
        ),
        controlsWidth: Math.round(controls.width),
        stageWidth: Math.round(stageList.width),
        clockWidth: Math.round(clock.width),
        targetHeights,
      };
    });
    check(layout.scrollWidth <= width + 1, `horizontal overflow at ${width}px`);
    check(layout.charts.length === 2, "lab charts disappeared");
    check(layout.charts.every((height) => height > 100 && height < 1500), `chart height is wrong at ${width}px`);
    if (width === 390) {
      check(layout.stageWidth >= layout.controlsWidth - 2, "mobile stage list collapsed");
      check(layout.clockWidth >= layout.controlsWidth - 2, "mobile sampling clock collapsed");
      check(
        layout.targetHeights.every((height) => height >= 44),
        `mobile control target below 44px: ${layout.targetHeights.join(", ")}`
      );
    }
  }

  check(errors.length === 0, `console errors: ${errors.join(" | ")}`);
  await context.close();

  const reducedContext = await browser.newContext({
    viewport: { width: 1440, height: 900 },
    reducedMotion: "reduce",
  });
  const reduced = await preparePage(reducedContext);
  const reducedState = await reduced.page.evaluate(() => ({
    reduced: matchMedia("(prefers-reduced-motion: reduce)").matches,
    state: document.querySelector("#bench")?.dataset.state,
    sky: document.querySelectorAll("#sky canvas").length,
  }));
  check(reducedState.reduced, "reduced-motion preference was not applied");
  check(reducedState.state === "ready", "reduced-motion page did not load the lab");
  check(reducedState.sky > 0, "reduced-motion page lost the sky canvas");
  check(reduced.errors.length === 0, `console errors in reduced motion: ${reduced.errors.join(" | ")}`);
  await reducedContext.close();

  const errorContext = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  const errorPage = await errorContext.newPage();
  await errorPage.route("**/data/lab.json", (route) => route.abort());
  await errorPage.goto(baseUrl, { waitUntil: "load" });
  await errorPage.waitForTimeout(1200);
  const errorState = await errorPage.evaluate(() => ({
    state: document.querySelector("#bench")?.dataset.state,
    shells: document.querySelectorAll(".chart-shell.is-error").length,
    status: document.querySelector("#lab-status")?.textContent,
    fallback: getComputedStyle(document.querySelector(".chart-shell.is-error .chart-fallback")).visibility,
  }));
  check(errorState.state === "error", "load error state was not set");
  check(errorState.shells > 0, "error fallback shells were not marked");
  check(errorState.status.includes("Could not load data/lab.json"), "load error message is missing");
  check(errorState.fallback === "visible", "fallback image is not visible on load error");
  await errorContext.close();

  const fieldErrorContext = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  const fieldErrorPage = await fieldErrorContext.newPage();
  await fieldErrorPage.route("**/data/sweep_pam4.csv", (route) => route.abort());
  await fieldErrorPage.goto(baseUrl, { waitUntil: "load" });
  await fieldErrorPage.waitForSelector("#bench[data-state=ready]", { timeout: 15000 });
  await fieldErrorPage.waitForSelector('.field__plot[data-state="error"]', { timeout: 10000 });
  const fieldErrorState = await fieldErrorPage.evaluate(() => ({
    state: document.querySelector(".field__plot")?.dataset.state,
    error: document.querySelector(".field__plot")?.classList.contains("is-error"),
    fallback: getComputedStyle(document.querySelector(".field__plot .chart-fallback")).visibility,
    labState: document.querySelector("#bench")?.dataset.state,
    readoutHidden: document.querySelector("#field-readout")?.hidden,
    detailsHidden: document.querySelector("#field-data")?.hidden,
  }));
  check(fieldErrorState.state === "error", "field error state was not set");
  check(fieldErrorState.error, "field fallback shell was not marked");
  check(fieldErrorState.fallback === "visible", "field fallback image is not visible on load error");
  check(fieldErrorState.labState === "ready", "lab should still work when the sweep CSV fails");
  check(fieldErrorState.readoutHidden && fieldErrorState.detailsHidden, "field readout/table should stay hidden on load error");
  await fieldErrorContext.close();

  const noJsContext = await browser.newContext({
    viewport: { width: 1440, height: 900 },
    javaScriptEnabled: false,
  });
  const noJsPage = await noJsContext.newPage();
  await noJsPage.goto(baseUrl, { waitUntil: "load" });
  await noJsPage.waitForTimeout(800);
  const noJsState = await noJsPage.evaluate(() => ({
    noJs: document.documentElement.classList.contains("no-js"),
    fallback: getComputedStyle(document.querySelector(".chart-shell--hero .chart-fallback")).visibility,
    controls: getComputedStyle(document.querySelector(".bench__controls")).display,
    labCanvas: getComputedStyle(document.querySelector("#lab-eye")).display,
    fieldCanvas: getComputedStyle(document.querySelector("#field-map")).display,
    fieldFallback: getComputedStyle(document.querySelector(".field__plot .chart-fallback")).visibility,
    fieldReadoutHidden: document.querySelector("#field-readout").hidden,
    fieldDetailsHidden: document.querySelector("#field-data").hidden,
  }));
  check(noJsState.noJs, "no-js class is missing");
  check(noJsState.fallback === "visible", "hero fallback is missing without JavaScript");
  check(noJsState.controls === "none", "lab controls are visible without JavaScript");
  check(noJsState.labCanvas === "none", "lab canvases are visible without JavaScript");
  check(noJsState.fieldCanvas === "none", "field canvas is visible without JavaScript");
  check(noJsState.fieldFallback === "visible", "field fallback is missing without JavaScript");
  check(noJsState.fieldReadoutHidden && noJsState.fieldDetailsHidden, "field readout/table should stay hidden without JavaScript");
  await noJsContext.close();

  console.log(`PASS ${checks} site checks`);
} catch (error) {
  console.error("FAIL", error.message);
  process.exitCode = 1;
} finally {
  await browser.close();
  await new Promise((resolve) => server.close(resolve));
}
