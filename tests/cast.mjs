// Photographs the cast: node tests/cast.mjs [set ...]. Pictures land in shots/.
import { open, page, serve } from "./browser.mjs";

const faces = (keep) => [0, 1, 2, 3].filter((i) => i !== keep).map((i) => `face${i}`);
const SETS = {
  face: [
    [
      ["mover", 1.2, 2.9, 12, faces(0)],
      ["mover", 1.8, 2.9, -12, faces(1)],
    ],
    [1.5, 0.98, 4.4],
    [1.5, 0.86, 2.9],
  ],
  movers: [
    [
      ["mover", 0.2, 1.2, 25, faces(0)],
      ["mover", 1.05, 1.0, 5, faces(1)],
      ["mover", 1.9, 1.0, -8, faces(2)],
      ["mover", 2.75, 1.2, -25, faces(3)],
    ],
    [1.5, 1.0, 4.6],
    [1.5, 0.62, 1.0],
  ],
  lodger: [
    [
      ["lodger", 1.6, 0.4, 12],
      ["mover", 2.7, 1.0, -20, faces(0)],
    ],
    [1.5, 1.2, 6.6],
    [1.8, 1.55, 0.4],
  ],
  tools: [
    [
      ["belittler", 0.8, 3.2, -50],
      ["gulp", 1.6, 3.2, -50],
      ["upsy", 2.4, 3.2, -50],
    ],
    [1.6, 0.85, 5.0],
    [1.6, 0.12, 3.2],
  ],
  small: [
    [
      ["photo", 0.3, 2.6, 15],
      ["trophy", 0.95, 2.6, 0],
      ["goldfish", 1.5, 2.6, 0],
      ["globe", 2.1, 2.6, 0],
      ["phone", 2.7, 2.6, -15],
    ],
    [1.5, 0.95, 5.2],
    [1.5, 0.2, 2.6],
  ],
  large: [
    [
      ["clock", -0.3, 0.4, 20],
      ["piano", 1.1, 0.2, 5],
      ["horse", 2.7, 0.4, -50],
      ["cake", 0.4, 1.9, 0],
      ["jack", 1.5, 1.9, 0],
      ["postbox", 2.4, 1.9, -10],
    ],
    [1.3, 1.6, 5.8],
    [1.3, 0.75, 0.6],
  ],
};
const [server, browser] = await Promise.all([serve(), open()]);
const errors = [];
const context = await browser.newContext({ viewport: { width: 1280, height: 720 } });
const tab = await page(context, errors);
await tab.goto(`${server.url}gallery.html`);
await tab.waitForFunction(() => window.gallery);
for (const [name, set] of Object.entries(SETS)) {
  if (process.argv.length > 2 && !process.argv.includes(name)) continue;
  const names = await tab.evaluate((s) => window.gallery.things(...s), set);
  if (name === "lodger") console.log([...new Set(names)].join(" "));
  await tab.screenshot({ path: `shots/cast_${name}.png` });
}
if (errors.length) console.log([...new Set(errors)].slice(0, 6).join("\n"));
await browser.close();
await server.close();
