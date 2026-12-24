// Shared by every browser check: a hidden Edge on the real graphics card, and a dev server.
import { chromium } from "playwright-core";
import { createServer } from "vite";

export async function serve() {
  const server = await createServer({ logLevel: "silent", server: { port: 0, strictPort: false } });
  await server.listen();
  return { url: server.resolvedUrls.local[0], close: () => server.close() };
}

export async function open() {
  return chromium.launch({
    channel: "msedge",
    headless: true,
    args: [
      "--use-angle=d3d11",
      "--enable-gpu",
      "--ignore-gpu-blocklist",
      "--mute-audio",
      "--autoplay-policy=no-user-gesture-required",
      "--disable-background-timer-throttling",
      "--disable-renderer-backgrounding",
      "--disable-backgrounding-occluded-windows",
    ],
  });
}

/** A shader error prints the whole shader; the lines that say what is wrong are enough. */
function brief(m) {
  const lines = m.text().split("\n");
  const wrong = lines.filter((l) => l.startsWith("ERROR:"));
  return `${m.type()}: ${wrong.length ? wrong.slice(0, 3).join(" | ") : lines.slice(0, 2).join(" ").slice(0, 260)}`;
}

/** A page that reports its errors and can never take the real mouse. */
export async function page(context, errors) {
  const tab = await context.newPage();
  await tab.addInitScript(() => {
    let held = null;
    Element.prototype.requestPointerLock = function () {
      held = this;
      document.dispatchEvent(new Event("pointerlockchange"));
      return Promise.resolve();
    };
    Document.prototype.exitPointerLock = () => {
      held = null;
      document.dispatchEvent(new Event("pointerlockchange"));
    };
    Object.defineProperty(Document.prototype, "pointerLockElement", { get: () => held });
  });
  tab.on("pageerror", (e) => errors.push(e.stack ?? e.message));
  tab.on("console", (m) => {
    if (["error", "warning"].includes(m.type())) errors.push(brief(m));
  });
  return tab;
}
