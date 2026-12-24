// Two separate browsers meeting over the real internet broker, on the built page: node tests/online.mjs [url]
// Without a url it needs `npm run build` first. Only a random room code and this computer's address leave the machine.
import assert from "node:assert/strict";
import { preview } from "vite";
import { open, page } from "./browser.mjs";

const server = process.argv[2] ? null : await preview({ logLevel: "silent", preview: { port: 0 } });
const url = process.argv[2] ?? server.resolvedUrls.local[0];
const browser = await open();
const errors = [];
let code = 0;
try {
  const [a, b] = await Promise.all(
    [0, 1].map(async () => {
      const context = await browser.newContext({ viewport: { width: 960, height: 540 } });
      const tab = await page(context, errors);
      await tab.goto(url);
      await tab.waitForSelector("#menu", { timeout: 40000 });
      return tab;
    }),
  );
  await a.click("text=Open a van");
  await a.waitForSelector(".codeword", { timeout: 15000 });
  const room = await a.textContent(".codeword");
  await b.fill('[aria-label="Room code"]', room);
  await b.click('button:text-is("Join")');
  await b.waitForSelector(".namecard", { timeout: 20000 });
  await a.click("#go");
  // The published page has no way in for tests, so read what the guest sees. The clock only moves
  // when the host's snapshots arrive; its first five minutes take 6.25 s.
  await b.waitForSelector("#hud #clock", { timeout: 20000 });
  await b.waitForFunction(() => document.querySelector("#clock").textContent === "23:05", null, {
    timeout: 15000,
  });
  await Promise.all([
    a.screenshot({ path: "shots/online_host.png" }),
    b.screenshot({ path: "shots/online_guest.png" }),
  ]);
  assert.equal(await b.locator("#error").count(), 0);
  console.log(`ok   met over the internet at ${url}, and the guest's clock follows the host's night`);
} catch (error) {
  code = 1;
  console.log("FAIL", error.message.split("\n").slice(0, 4).join(" "));
}
for (const e of new Set(errors)) if (!e.includes("X3595")) console.log("    ", e);
await browser.close();
if (server) await new Promise((done) => server.httpServer.close(done));
process.exit(code);
