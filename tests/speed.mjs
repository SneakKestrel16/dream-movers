// How long the graphics card needs for a frame: node tests/speed.mjs [width height]
import { open, page, serve } from "./browser.mjs";

const [width, height] = process.argv.length > 3 ? process.argv.slice(2).map(Number) : [2560, 1440];
const [server, browser] = await Promise.all([serve(), open()]);
const context = await browser.newContext({ viewport: { width, height } });
const tab = await page(context, []);
await tab.goto(`${server.url}?net=local&seed=12`);
await tab.waitForSelector("#menu", { timeout: 40000 });
await tab.click("text=Open a van");
await tab.click("#go");
await tab.waitForFunction(() => window.game.round?.debug.snap);
await new Promise((r) => setTimeout(r, 2600));
for (const quality of ["high", "medium", "low"]) {
  const line = await tab.evaluate(async (quality) => {
    const { view, round, host } = window.game;
    view.setQuality(quality);
    const gl = view.renderer.getContext();
    const done = () => gl.readPixels(0, 0, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, new Uint8Array(4));
    const out = [];
    for (const at of host.sim.layout) {
      round.me.teleport([at.x * 16 + 4.6, 0.05, at.z * 16 + 4.9], 0.75);
      for (let i = 0; i < 4; i++) round.frame(0.016);
      done();
      const from = performance.now();
      for (let i = 0; i < 30; i++) round.frame(0.016);
      done();
      out.push(`${at.room} ${((performance.now() - from) / 30).toFixed(1)}`);
    }
    return `${quality}: ${out.join(", ")} ms (${view.renderer.info.render.calls} draws)`;
  }, quality);
  console.log(line);
}
await browser.close();
await server.close();
