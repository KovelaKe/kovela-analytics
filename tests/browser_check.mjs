// Open every page in a hidden Chrome at phone, laptop and desktop widths, in light and dark mode.
// Saves a screenshot of each to tests/screenshots/ and reports anything that sticks out of the
// screen or out of its card.
//
//   1. Start the app first:          streamlit run app.py
//   2. Then, in another terminal:    node tests/browser_check.mjs
//
// Needs Node 22+ (for the built-in WebSocket) and Google Chrome. If Chrome isn't in the usual
// place, set CHROME_PATH. If the app isn't on port 8501, set APP_URL (e.g. http://localhost:8599).

import { spawn } from "node:child_process";
import { mkdirSync, mkdtempSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

const APP = process.env.APP_URL || "http://localhost:8501";
const CHROME =
  process.env.CHROME_PATH ||
  (process.platform === "win32"
    ? "C:/Program Files/Google/Chrome/Application/chrome.exe"
    : process.platform === "darwin"
      ? "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
      : "google-chrome");
// ONLY=ask-kovela (or a comma list) checks just those pages
const ALL_PAGES = ["", "products-profit", "customers", "stock-levels", "expiry-risk", "stock-loss", "branch-transfers", "suppliers", "ask-kovela"];
const PAGES = process.env.ONLY ? process.env.ONLY.split(",") : ALL_PAGES;
const WIDTHS = [390, 1024, 1440];
const OUT = join(process.cwd(), "tests", "screenshots");
const PORT = 9333;

mkdirSync(OUT, { recursive: true });
const chrome = spawn(CHROME, [
  "--headless=new", "--disable-gpu", "--hide-scrollbars",
  `--remote-debugging-port=${PORT}`, `--user-data-dir=${mkdtempSync(join(tmpdir(), "kovela-check-"))}`, "about:blank",
]);
const wait = (ms) => new Promise((r) => setTimeout(r, ms));

let target;
for (let i = 0; i < 30 && !target; i++) {
  await wait(500);
  try {
    target = (await (await fetch(`http://127.0.0.1:${PORT}/json/list`)).json()).find((t) => t.type === "page");
  } catch {}
}
if (!target) throw new Error("Chrome didn't start. Set CHROME_PATH to chrome.exe.");

const ws = new WebSocket(target.webSocketDebuggerUrl);
let id = 0;
const pending = new Map();
ws.onmessage = (e) => {
  const m = JSON.parse(e.data);
  if (m.id && pending.has(m.id)) { pending.get(m.id)(m); pending.delete(m.id); }
};
await new Promise((r) => (ws.onopen = r));
const send = (method, params = {}) => new Promise((r) => { const i = ++id; pending.set(i, r); ws.send(JSON.stringify({ id: i, method, params })); });
const run = async (expression) => (await send("Runtime.evaluate", { expression, returnByValue: true })).result.result.value;

// How far (in px) anything sticks out of the screen, and out of its card
const MEASURE = `(() => {
  const vw = document.documentElement.clientWidth;
  let page = document.documentElement.scrollWidth - vw, card = -999;
  for (const el of document.querySelectorAll('.k-band-row span, .k-pay-row span, .k-list-row div, .k-kpi div')) {
    const box = el.closest('div[class*="st-key-k_card"], .k-kpis'); if (!box) continue;
    card = Math.max(card, el.getBoundingClientRect().right - box.getBoundingClientRect().right);
  }
  return { page, card: Math.round(card) };
})()`;

let problems = 0;
for (const dark of [false, true]) {
  await send("Emulation.setEmulatedMedia", { features: [{ name: "prefers-color-scheme", value: dark ? "dark" : "light" }] });
  for (const width of WIDTHS) {
    await send("Emulation.setDeviceMetricsOverride", { width, height: 1400, deviceScaleFactor: 1, mobile: width < 700 });
    for (const page of PAGES) {
      await send("Page.navigate", { url: `${APP}/${page}` });
      for (let i = 0; i < 60; i++) {
        await wait(1000);
        // loaded = the number tiles are there (dashboard pages) or the question box is (Ask Kovela)
        if (await run(`!!document.querySelector('.k-kpis, .st-key-k_card_ask, .st-key-k_card_offline') && !document.querySelector('[data-testid="stStatusWidget"]')`)) break;
      }
      await wait(2000);
      const m = await run(MEASURE);
      const bad = m.page > 0 || m.card > 1;
      problems += bad;
      const name = `${page || "sales-overview"}-${width}${dark ? "-dark" : ""}.png`;
      const shot = await send("Page.captureScreenshot", { format: "png", captureBeyondViewport: true });
      writeFileSync(join(OUT, name), Buffer.from(shot.result.data, "base64"));
      console.log(`${bad ? "PROBLEM" : "ok     "} ${name.padEnd(34)} sticks out of screen: ${m.page}px, of a card: ${Math.max(m.card, 0)}px`);
    }
  }
}
console.log(`\n${problems} problem(s). Screenshots are in tests/screenshots/ - look at them too.`);
ws.close();
chrome.kill();
process.exit(problems ? 1 : 0);
