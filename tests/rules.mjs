// The rules, without a browser: node tests/rules.mjs

import assert from "node:assert/strict";
import { defaults, rebind, restored } from "../src/settings.ts";
import { carried, makeLayout, placed, Rng, shiftLayout } from "../src/sim/layout.ts";
import { Nav } from "../src/sim/nav.ts";
import { Sim } from "../src/sim/sim.ts";
import { R, rooms, things } from "./load.mjs";

const checks = [];
const check = (name, run) => checks.push([name, run]);
const run = (sim, seconds, each) => {
  for (let i = 0; i < seconds * 60; i++) {
    each?.(i / 60);
    sim.step();
  }
};
const report = (sim, id, change) => {
  const p = sim.players.get(id);
  sim.report(id, { ...p.seen, v: sim.v, ...change });
};
const make = (seed = 5, ids = ["a"], night = 1) => new Sim(R, rooms, things, seed, night, ids);
/** A memory of that kind, made if tonight has none. */
const one = (sim, kind) => {
  if (!sim.memories.some((q) => q.kind === kind)) sim.remember(kind, "sleeper", [5.5, 0.3, 0], 1);
  return sim.memories.find((q) => q.kind === kind);
};
const near = (a, b, d = 0.05) => Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]) < d;

check("settings survive old saves, nonsense and swapped keys", () => {
  const fresh = defaults();
  assert.deepEqual(restored(null), fresh);
  assert.deepEqual(restored({ quality: "ultra", fov: "wide", volume: Number.NaN, spare: 1 }), fresh);
  const old = restored({ volume: 0.3, invert: true, quality: "low" }); // from before there was more
  assert.deepEqual([old.volume, old.invert, old.quality, old.fov], [0.3, true, "low", 60]);
  assert.deepEqual(restored({ binds: { KeyF: "KeyG" } }).binds, fresh.binds, "two actions on one key");
  const swapped = rebind(fresh.binds, "KeyF", "KeyG");
  assert.deepEqual([swapped.KeyF, swapped.KeyG], ["KeyG", "KeyF"]);
  assert.deepEqual(restored({ binds: swapped }).binds, swapped);
  assert.equal(new Set(Object.values(rebind(swapped, "Space", "Mouse3"))).size, Object.keys(swapped).length);
});
check("every room can be walked to from every other, whatever the house does", () => {
  const nav = new Nav(rooms);
  const open = (r) => nav.point(nav.nearest(...(([x, , z]) => [x, z])(placed(r, [0.8, 0, 4.6]))));
  for (let seed = 1; seed <= 25; seed++) {
    const rng = new Rng(seed);
    let layout = makeLayout(rng);
    for (let k = 0; k < 3; k++, layout = shiftLayout(layout, rng)) {
      nav.arrange(layout);
      const inside = layout.filter((p) => p.room !== "kerb");
      for (const a of inside)
        assert(
          nav.path(open(inside[0]), open(a)).length || a === inside[0],
          `seed ${seed}: no way to the ${a.room}`,
        );
    }
  }
});
check("every open doorway is clear from one room's middle ring to the next", () => {
  const sim = make(3);
  run(sim, 0.1); // rays find nothing before the first step
  assert(sim.clearance([5.6, 1, 0], [1, 0, 0.5], 6) < 5.9, "rays go through walls");
  for (const from of sim.layout)
    for (const [dx, dz] of [
      [1, 0],
      [0, 1],
    ]) {
      const to = sim.layout.find((p) => p.x === from.x + dx && p.z === from.z + dz);
      if (
        !to ||
        ((from.room === "kerb" || to.room === "kerb") && from.room !== "sleeper" && to.room !== "sleeper")
      )
        continue;
      for (const y of [0.35, 0.8, 1.4, 2.4])
        for (const off of [-0.8, 0, 0.8]) {
          const start = [from.x * 16 + dx * 5.6 + dz * off, y, from.z * 16 + dz * 5.6 + dx * off];
          const clear = sim.clearance(start, [dx, 0, dz], 4.6);
          assert(
            clear > 4.5,
            `${from.room} to ${to.room}: blocked after ${clear.toFixed(2)} m at height ${y}`,
          );
        }
    }
});
check("a shift keeps five rooms in five cells and carries people along", () => {
  const rng = new Rng(3);
  const before = makeLayout(rng);
  const after = shiftLayout(before, rng);
  assert.equal(new Set(after.map((p) => `${p.x},${p.z}`)).size, 7);
  assert(after.some((p, i) => p.x !== before[i].x || p.z !== before[i].z));
  for (const [i, r] of before.entries())
    assert(near(carried(before, after, placed(r, [1, 0, 2])), placed(after[i], [1, 0, 2])));
});
check("memories come to rest where they were put, undamaged, and hold enough winks", () => {
  for (const hands of [1, 2, 4]) {
    const sim = make(hands * 7, ["a", "b", "c", "d"].slice(0, hands));
    sim.lodger.wakeAt = 1e9;
    run(sim, 6);
    const worth = sim.memories.reduce((a, m) => a + m.worth, 0);
    assert(worth > 60, `only ${worth} winks for ${hands}`);
    for (const m of sim.memories) {
      const p = m.body.translation();
      assert(p.y > -0.2 && p.y < 2.5, `${m.kind} at height ${p.y} in the ${m.home}`);
      assert(m.condition === 1, `${m.kind} broke by itself in the ${m.home}`);
      assert(
        m.body.isSleeping() || Math.hypot(...Object.values(m.body.linvel())) < 0.1,
        `${m.kind} never settles`,
      );
    }
  }
});
check("a mover lifts a small memory, carries it and packs it in the van", () => {
  const sim = make(11);
  sim.lodger.wakeAt = 1e9;
  run(sim, 2);
  const m = sim.memories.find((q) => q.shape.size_class === "small");
  const van = placed(sim.kerb, rooms.kerb.marks.cargo);
  sim.show(m, [van[0] - 0.6, 0.2, van[2] - 4.9]); // at the foot of the ramp
  run(sim, 1);
  const at = m.body.translation();
  report(sim, "a", { p: [at.x, 0, at.z - 1], yaw: Math.PI });
  sim.act("a", { a: "grab", m: m.i, at: [0, 0.1, 0] });
  assert(sim.players.get("a").grab, "could not reach it");
  const goal = [van[0], van[1] + 0.2, van[2] - 0.8];
  const from = [at.x, 1.7, at.z];
  run(sim, 5, (t) => {
    const k = Math.min(1, t / 3.5);
    const hold = from.map((v, i) => v + (goal[i] - v) * k);
    report(sim, "a", { p: [hold[0], 0.7 * k, hold[2] - 1.2], hold });
  });
  sim.act("a", { a: "drop" });
  run(sim, 2.5);
  assert.equal(m.where, 1, "not packed");
  assert(sim.bank > 0);
});
check("one mover cannot lift the piano in a full crew, three can", () => {
  const ids = ["a", "b", "c", "d"];
  const lift = (count) => {
    const sim = make(21, ids);
    sim.lodger.wakeAt = 1e9;
    sim.remember("piano", "sleeper", [0, 0.2, 5.6], 1);
    const m = sim.memories.at(-1);
    run(sim, 1.5);
    const y = m.body.translation().y;
    ids.slice(0, count).forEach((id, i) => {
      const at = [
        [-0.6, 1.0, 0],
        [0.6, 1.0, 0],
        [0, 1.0, 0.1],
        [0, 1, 0],
      ][i];
      const w = sim.worldPoint(m, at);
      report(sim, id, { p: [w[0], 0, w[2] + 1], hold: [w[0], w[1] + 0.6, w[2]] });
      sim.act(id, { a: "grab", m: m.i, at });
    });
    run(sim, 2);
    return m.body.translation().y - y;
  };
  assert(lift(1) < 0.15, "one was enough");
  assert(lift(2) < 0.15, "two were enough");
  assert(lift(3) > 0.3, "three were not enough");
});
check("knocks cost winks, fragile things more, and trouble the sleeper", () => {
  const sim = make(31);
  sim.lodger.wakeAt = 1e9;
  run(sim, 3);
  const drop = (kind) => {
    const m = one(sim, kind);
    sim.show(m, [5.6, 2.6, 5.5]);
    run(sim, 2);
    return 1 - m.condition;
  };
  const before = sim.stir;
  const [tough, frail] = [drop("trophy"), drop("goldfish")];
  assert(frail > tough && tough > 0, `trophy ${tough}, goldfish ${frail}`);
  assert(sim.stir > before + 1);
});
check("the tools do what they are for, and an insulted one bites back", () => {
  const sim = make(41, ["a", "b"]);
  sim.lodger.wakeAt = 1e9;
  run(sim, 2);
  const m = one(sim, "postbox");
  sim.show(m, [5.6, 0.1, 1]);
  run(sim, 1.5);
  const press = (tool, grudge = 0) => {
    for (const t of sim.tools) t.owner = null;
    sim.tools[tool].grudge = grudge;
    sim.tools[tool].p = [5.6, 0, 3.4];
    report(sim, "a", { p: [5.6, 0, 3.4], yaw: 0, pitch: -0.2, use: false });
    sim.act("a", { a: "tool", i: tool });
    assert.equal(sim.players.get("a").tool, tool);
    run(sim, 1.6);
    report(sim, "a", { use: true });
    run(sim, 0.1);
    report(sim, "a", { use: false });
    run(sim, 1);
  };
  press(0);
  assert(m.scale < 0.5, `scale ${m.scale}`);
  m.wanted = 1;
  m.reverts = 0;
  press(2);
  assert.equal(m.balloons.length, 1);
  m.balloons = [];
  let bitten = 0;
  for (let i = 0; i < 6; i++) {
    press(0, 100);
    bitten += sim.players.get("a").tally.backfired;
  }
  assert(bitten > 0, "never backfired");
  const g = 80;
  sim.tools[0].grudge = g;
  report(sim, "a", { sorry: true });
  run(sim, 1);
  assert(sim.tools[0].grudge < g - 20);
});
check("Gulp swallows a small memory and spits it out again", () => {
  const sim = make(51);
  sim.lodger.wakeAt = 1e9;
  sim.remember("trophy", "sleeper", [5.6, 0.3, 1.4], 1);
  const m = sim.memories.at(-1);
  run(sim, 1);
  sim.tools[1].grudge = 0;
  sim.tools[1].p = [5.6, 0, 4];
  report(sim, "a", { p: [5.6, 0, 4], yaw: 0, pitch: -0.3 });
  sim.act("a", { a: "tool", i: 1 });
  report(sim, "a", { use: true });
  run(sim, 3);
  assert.equal(m.where, 2, `at ${Object.values(m.body.translation())}`);
  report(sim, "a", { use: false });
  run(sim, 1);
  report(sim, "a", { use: true });
  run(sim, 0.2);
  assert.equal(m.where, 0);
});
check("the Lodger finds whoever stands in his light, and they come back wrong", () => {
  const sim = make(61);
  sim.lodger.wakeAt = 0;
  run(sim, 0.2);
  assert(sim.lodger.present);
  Object.assign(sim.lodger, { p: [4.8, 0, 0], yaw: Math.PI, path: [] });
  report(sim, "a", { p: [4.8, 0, 5], lamp: true });
  const seen = [];
  run(sim, 20, () => {
    report(sim, "a", {});
    seen.push(...sim.drain().map((e) => e.e));
  });
  assert(seen.includes("caught"), `saw only ${[...new Set(seen)]}`);
  assert(seen.includes("boxed"));
  assert.equal(sim.players.get("a").wrong.length, 1);
});
check("the kerb is safe, and hiding in the dark works", () => {
  const sim = make(71);
  sim.lodger.wakeAt = 0;
  run(sim, 0.2);
  sim.lodger.p = [4.8, 0, 0];
  sim.lodger.yaw = Math.PI;
  report(sim, "a", { p: [4.8, 0, 5], lamp: false, crouch: true });
  assert(!sim.lodger.sees(sim.players.get("a")));
  report(sim, "a", { lamp: true, crouch: false });
  assert(sim.lodger.sees(sim.players.get("a")));
  report(sim, "a", { p: [0, 0, 12] });
  sim.lodger.p = [0, 0, 5.5];
  assert(!sim.lodger.sees(sim.players.get("a")));
});
check("a heavy thing dropped on the Lodger frees whoever he holds", () => {
  const sim = make(81, ["a", "b"]);
  sim.lodger.wakeAt = 0;
  run(sim, 0.1);
  sim.lodger.p = [4.8, 0, 2];
  sim.lodger.mode = "grab";
  sim.lodger.victim = "a";
  sim.catch(sim.players.get("a"));
  sim.lodger.struck([4.9, 1.5, 2], 60);
  assert.equal(sim.players.get("a").state, "ok");
  assert.equal(sim.lodger.mode, "stunned");
});
check("the bell ends the night only once forty winks are packed", () => {
  const sim = make(91);
  const bell = placed(sim.kerb, rooms.kerb.marks.bell);
  report(sim, "a", { p: [bell[0], 0, bell[2] + 1] });
  sim.act("a", { a: "bell" });
  assert(!sim.over);
  sim.bank = 40;
  sim.act("a", { a: "bell" });
  assert(sim.over);
  assert(sim.drain().some((e) => e.e === "end" && e.result.won));
});
check("a whole night passes without anything escaping the house", () => {
  const sim = make(101, ["a", "b", "c", "d"]);
  sim.stir = 80;
  run(sim, 599);
  assert(sim.v > 4, `only ${sim.v - 1} shifts`);
  for (const m of sim.memories)
    assert(
      m.body.translation().y > -1 && m.body.translation().y < 8,
      `${m.kind} is at ${m.body.translation().y}`,
    );
  run(sim, 2);
  assert(sim.over);
});

const only = process.argv[2];
let bad = 0;
for (const [name, body] of checks) {
  if (only && !name.includes(only)) continue;
  const from = performance.now();
  try {
    body();
    console.log(`ok   ${name} (${Math.round(performance.now() - from)} ms)`);
  } catch (error) {
    bad++;
    console.log(
      `FAIL ${name}\n     ${error.message}\n     ${error.stack
        .split("\n")
        .find((l) => l.includes("rules.mjs"))
        ?.trim()}`,
    );
  }
}
process.exit(bad ? 1 : 0);
