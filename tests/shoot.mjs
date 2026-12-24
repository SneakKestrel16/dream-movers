// Photographs rooms: node tests/shoot.mjs [room ...]. Pictures land in shots/.
import { open, page, serve } from "./browser.mjs";

const VIEWS = {
  sleeper: [
    [-5.6, 1.5, 5.6],
    [0.6, 2.0, -1.6],
  ],
  "sleeper face": [
    [1.6, 4.3, 0.6],
    [0, 2.7, -2.6],
  ],
  kitchen: [
    [-5.6, 1.3, 5.4],
    [0.8, 2.1, -0.4],
  ],
  classroom: [
    [-0.6, 1.4, -5.6],
    [1.2, 1.2, 2.5],
  ],
  bathroom: [
    [-5.4, 1.6, 4.4],
    [2.6, 1.5, -2.6],
  ],
  stage: [
    [-1.0, 1.3, 6.4],
    [0.3, 1.9, 0],
  ],
  dentist: [
    [1.8, 1.3, 6.2],
    [-1.4, 1.5, -2],
  ],
  kerb: [
    [3.4, 1.5, 5.2],
    [-1.6, 1.7, -2.6],
  ],
  "kerb van": [
    [0.6, 1.5, -5.4],
    [-3.2, 1.6, 1.0],
  ],
};
const names = process.argv.slice(2).filter((a) => !a.startsWith("--"));
const [server, browser] = await Promise.all([serve(), open()]);
const errors = [];
const context = await browser.newContext({ viewport: { width: 1280, height: 720 } });
const tab = await page(context, errors);
await tab.goto(`${server.url}gallery.html`);
await tab.waitForFunction(() => window.gallery);
for (const view of names.length
  ? Object.keys(VIEWS).filter((v) => names.includes(v.split(" ")[0]))
  : Object.keys(VIEWS)) {
  const [name] = view.split(" ");
  for (const [mood, value] of [
    ["calm", 0],
    ["mare", 1],
  ]) {
    const info = await tab.evaluate(
      ([n, m, v]) => window.gallery.room(n, m, ...v),
      [name, value, VIEWS[view]],
    );
    await tab.screenshot({ path: `shots/${view.replace(" ", "_")}_${mood}.png` });
    if (mood === "calm") console.log(view, JSON.stringify(info));
  }
}
if (errors.length) console.log([...new Set(errors)].slice(0, 6).join("\n"));
await browser.close();
await server.close();
