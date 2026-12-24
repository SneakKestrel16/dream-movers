// The game in a hidden browser: node tests/play.mjs [crew|lodger|end]
// Scenarios have their own browser storage and rooms, so they run side by side.
import assert from "node:assert/strict";
import { open, page, serve } from "./browser.mjs";

const wait = (ms) => new Promise((r) => setTimeout(r, ms));
const shot = (tab, name) => tab.screenshot({ path: `shots/play_${name}.png` });
const _see = (t) => t.evaluate(() => window.game.round.debug);

/** Opens the game and hosts a night, alone. */
async function alone(context, errors, url) {
  const host = await page(context, errors);
  await host.goto(url);
  await host.waitForSelector("#menu", { timeout: 40000 });
  await host.click("text=Open a van");
  await host.click("#go");
  await host.waitForFunction(() => window.game.round?.debug.snap);
  await wait(2900);
  return host;
}

async function crew(context, errors, url, step) {
  const [host, guest] = await Promise.all([page(context, errors), page(context, errors)]);
  await Promise.all([host.goto(url), guest.goto(url)]);
  await Promise.all([host, guest].map((t) => t.waitForSelector("#menu", { timeout: 40000 })));
  await wait(900);
  await shot(host, "menu");
  await host.fill('[aria-label="Your name"]', "Ada");
  await host.click("text=Open a van");
  await host.waitForSelector(".codeword");
  const code = await host.textContent(".codeword");
  await guest.fill('[aria-label="Your name"]', "Bert");
  await guest.fill('[aria-label="Room code"]', code);
  await guest.click('button:text-is("Join")');
  await guest.waitForSelector(".namecard");
  await host.waitForFunction(() => document.querySelectorAll(".namecard").length === 2);
  await wait(1800);
  await shot(host, "lobby");
  step(`joined ${code}`);

  await host.click("#go");
  await Promise.all([host, guest].map((t) => t.waitForFunction(() => window.game.round?.debug.snap)));
  await wait(3200);
  await shot(host, "start");
  const see = (t) => t.evaluate(() => window.game.round.debug);
  assert.equal((await see(guest)).snap.players.length, 2);
  step("both see two players");

  // Walk: the guest moves by keys and the host sees it.
  const before = (await see(guest)).p;
  await guest.bringToFront();
  await guest.keyboard.down("KeyW");
  await wait(700);
  await guest.keyboard.up("KeyW");
  await wait(300);
  const after = (await see(guest)).p;
  assert(Math.hypot(after[0] - before[0], after[2] - before[2]) > 0.8, "the guest did not move");
  const seen = await host.evaluate(() => window.game.host.sim.snapshot().players[1].p);
  assert(Math.hypot(after[0] - seen[0], after[2] - seen[2]) < 0.3, "the host thinks the guest is elsewhere");
  step("the host follows the guest");

  // Carry: put a memory in front of the guest, grab it with the mouse.
  await guest.evaluate(() => {
    const { me } = window.game.round;
    me.teleport([5.4, 0.05, 3.4], 0);
    me.pitch = -0.25;
  });
  const m = await host.evaluate(() => {
    const { sim } = window.game.host;
    const m = sim.memories.find((q) => q.shape.size_class === "small");
    sim.show(m, [5.4, 0.1, 1.7]);
    return m.i;
  });
  await guest.mouse.move(640, 360); // before aiming: moving the mouse turns the head
  await wait(900);
  const aim = await guest.evaluate((i) => {
    const { me, debug } = window.game.round;
    const p = debug.snap.memories[i].p;
    const e = me.eye;
    me.pitch = Math.atan2(p[1] + 0.12 - e[1], Math.hypot(p[0] - e[0], p[2] - e[2]));
    me.yaw = Math.atan2(-(p[0] - e[0]), -(p[2] - e[2]));
    return me.point(3);
  }, m);
  assert.equal(aim.hit?.m, m, `aims at ${JSON.stringify(aim)}`);
  await wait(200);
  await shot(guest, "aim");
  await guest.mouse.down();
  await wait(500);
  await guest.evaluate(() => {
    window.game.round.me.pitch = 0.05;
  });
  await wait(900);
  const held = await see(host);
  assert.equal(held.snap.players[1].hold, m, "the host does not agree it is held");
  assert(held.snap.memories[m].p[1] > 0.5, `only lifted to ${held.snap.memories[m].p[1]}`);
  await shot(guest, "carry");
  await host.evaluate(() => {
    const { me } = window.game.round;
    me.teleport([3.9, 0.05, 1.2], -2.3);
    me.pitch = -0.05;
  });
  await wait(700);
  await host.bringToFront();
  await wait(300);
  await shot(host, "mate");
  await guest.bringToFront();
  await guest.mouse.up();
  await wait(400);
  step("carried a memory over the network");

  // Rooms, the mood, and the shift.
  await host.bringToFront();
  await host.evaluate(() => {
    window.game.host.sim.shift();
  });
  await wait(700);
  const [a, b] = await Promise.all([see(host), see(guest)]);
  assert.equal(a.snap.v, b.snap.v);
  const same = await Promise.all(
    [host, guest].map((t) => t.evaluate(() => JSON.stringify(window.game.round.me.layout))),
  );
  assert.equal(same[0], same[1], "the houses differ after a shift");
  step("the house shifted for both");
}

async function lodger(context, errors, url, step) {
  const host = await alone(context, errors, url);
  // The Lodger, close up.
  await host.evaluate(() => {
    const { sim } = window.game.host;
    sim.stir = 60;
    sim.lodger.wake();
    Object.assign(sim.lodger, { p: [5, 0, -1.5], yaw: Math.PI, path: [], patience: 1e9 });
    sim.lodger.step = () => {};
    window.game.round.me.teleport([4.6, 0.05, 3.2], 0.06);
    window.game.round.me.pitch = 0.16;
  });
  await wait(900);
  await shot(host, "lodger");
  await host.evaluate(() => {
    const l = window.game.host.sim.lodger;
    delete l.step;
    l.patience = 0;
  });
  await host.waitForFunction(() => window.game.round.debug.state === "caught", null, { timeout: 9000 });
  await wait(900);
  await shot(host, "caught");
  await host.waitForFunction(() => window.game.round.debug.state === "boxed", null, { timeout: 6000 });
  await wait(900);
  await shot(host, "boxed");
  await host.waitForFunction(() => window.game.round.debug.state === "ok", null, { timeout: 6000 });
  step("caught, boxed and back");
  await wait(900);
  await shot(host, "wrong");
}

async function end(context, errors, url, step) {
  const host = await alone(context, errors, url);
  const info = () => host.evaluate(() => ({ ...window.game.view.renderer.info.memory }));
  const before = await info();
  for (const won of [true, false]) {
    await host.evaluate((won) => {
      const { sim } = window.game.host;
      sim.bank = won ? 41 : 12;
      sim.finish(won);
    }, won);
    await host.waitForSelector(".sheet .stamp", { timeout: 6000 });
    await wait(300);
    await shot(host, won ? "won" : "lost");
    await host.click("#next");
    await host.waitForFunction(() => window.game.round?.debug.snap?.t < 1.5);
    await wait(600);
  }
  assert.equal(await host.evaluate(() => window.game.room.night), 2);
  const after = await info();
  step(
    `invoice, next night, try again; textures ${before.textures} then ${after.textures}, geometries ${before.geometries} then ${after.geometries}`,
  );
}

/** A web server having a bad moment: every file fails once, and one sound never comes. */
async function patchy(context, errors, url, step) {
  const asked = new Set();
  await context.route(/\/assets\/.*\.(glb|json|webp|m4a)/, (route) => {
    const file = route.request().url();
    if (asked.has(file) && !file.endsWith("/bell.m4a")) return route.continue();
    asked.add(file);
    return route.fulfill({ status: 503, body: "busy" });
  });
  const tab = await page(context, errors);
  await tab.goto(url);
  await tab.waitForSelector("#menu", { timeout: 25000 });
  assert(asked.size > 100, `only ${asked.size} files were refused`);
  assert.equal(await tab.evaluate(() => window.game.sound.missing.join()), "bell");
  errors.splice(0, errors.length, ...errors.filter((e) => !e.includes("503") && !e.includes("bell")));
  step(`loaded although ${asked.size} files failed the first time`);
}

const scenarios = { crew, lodger, end, patchy };
const only = process.argv.slice(2);
const [server, browser] = await Promise.all([serve(), open()]);
const results = await Promise.all(
  Object.entries(scenarios)
    .filter(([name]) => !only.length || only.includes(name))
    .map(async ([name, play]) => {
      const errors = [];
      const said = [];
      const context = await browser.newContext({ viewport: { width: 1280, height: 720 } });
      let failed = null;
      try {
        await play(context, errors, `${server.url}?net=local&seed=12`, (text) => said.push(text));
      } catch (error) {
        failed = `${error.message.split("\n").slice(0, 5).join(" ")} (${error.stack
          .split("\n")
          .find((l) => l.includes("play.mjs"))
          ?.trim()})`;
      }
      const real = [...new Set(errors)].filter((e) => !e.includes("X3595")).slice(0, 6);
      return [name, said, failed, real];
    }),
);
for (const [name, said, failed, real] of results) {
  for (const line of said) console.log("ok  ", `${name}: ${line}`);
  if (failed) console.log("FAIL", `${name}: ${failed}`);
  for (const line of real) console.log("    ", line);
}
await browser.close();
await server.close();
process.exit(results.some(([, , failed, real]) => failed || real.length) ? 1 : 0);
