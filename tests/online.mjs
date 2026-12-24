// Two separate browsers meeting over the real internet broker, on the built page: node tests/online.mjs
// Needs `npm run build` first. Only a random room code and this computer's address leave the machine.
import assert from "node:assert/strict";
import { preview } from "vite";
import { open, page } from "./browser.mjs";

const server = await preview({ logLevel: "silent", preview: { port: 0 } });
const url = server.resolvedUrls.local[0];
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
  await b.waitForFunction(() => window.game.round?.debug.snap?.players.length === 2, null, {
    timeout: 15000,
  });
  const count = () => b.evaluate(() => window.game.round.debug.snap.t);
  const [t0, w0] = [await count(), performance.now()];
  await new Promise((r) => setTimeout(r, 3000));
  const rate = ((await count()) - t0) / ((performance.now() - w0) / 1000);
  assert(rate > 0.85 && rate < 1.15, `the guest's night runs at ${rate.toFixed(2)} of real time`);
  console.log(`ok   met over the internet; the guest's night runs at ${rate.toFixed(2)} of real time`);
} catch (error) {
  code = 1;
  console.log("FAIL", error.message.split("\n").slice(0, 4).join(" "));
}
for (const e of new Set(errors)) if (!e.includes("X3595")) console.log("    ", e);
await browser.close();
await new Promise((done) => server.httpServer.close(done));
process.exit(code);
