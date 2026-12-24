// Bots play whole nights: node tests/balance.mjs [seeds]. A minute of nights is split over processes.
// They walk real paths, haul real bodies and flee the Lodger, but never use tools or talk, so
// read these as comparisons between settings, not as a forecast for people.
import { fork } from "node:child_process";
import { availableParallelism } from "node:os";

const SIZES = [1, 2, 3, 4];

if (process.send) {
  const { placed, roomAt } = await import("../src/sim/layout.ts");
  const { Sim } = await import("../src/sim/sim.ts");
  const { R, rooms, things } = await import("./load.mjs");
  const flat = (a, b) => Math.hypot(a[0] - b[0], a[2] - b[2]);

  /** One night. Bots know where everything is once they have been in its room. */
  const night = (hands, seed) => {
    const ids = ["a", "b", "c", "d"].slice(0, hands);
    const sim = new Sim(R, rooms, things, seed, 1, ids);
    const bots = ids.map((id) => ({
      id,
      p: sim.players.get(id).seen.p,
      goal: null,
      path: [],
      think: 0,
      known: new Set(["sleeper"]),
      wait: 0,
    }));
    const van = placed(sim.kerb, rooms.kerb.marks.cargo);
    const ramp = [van[0] - 0.6, 0, van[2] - 4.6];
    const door = [0, 0, 6.2];
    const porch = [0, 0, 9.4];
    const count = { caught: 0, terror: 0, stir: 0, bumps: 0, lost: 0 };
    const trace = process.env.TRACE ? Number(process.env.TRACE) : 0;
    while (!sim.over && sim.t < (trace || 601)) {
      if (trace && Math.round(sim.t * 60) % 300 === 0) {
        const [b] = bots;
        const it = b.goal && Object.values(b.goal.body.translation()).map((v) => v.toFixed(1));
        console.log(
          sim.t.toFixed(0),
          roomAt(sim.layout, b.p[0], b.p[2])?.room,
          b.p.map((v) => v.toFixed(1)).join(),
          "goal",
          b.goal?.kind,
          it?.join(),
          "grab",
          !!sim.players.get(b.id).grab,
          "path",
          b.path.length,
          sim.lodger.mode,
          sim.bank,
        );
      }
      for (const b of bots) {
        const me = sim.players.get(b.id);
        if (me.state !== "ok") {
          if (me.state === "boxed") b.p = [...me.seen.p];
          b.goal = null;
          b.path = [];
          continue;
        }
        if (b.v !== sim.v) {
          b.v = sim.v;
          b.p = [...me.seen.p];
          b.path = [];
        }
        const outside = b.p[2] > 8;
        const here = roomAt(sim.layout, b.p[0], b.p[2])?.room;
        b.known.add(here);
        const l = sim.lodger;
        const scared = l.present && l.mode === "hunt" && !outside && flat(l.p, b.p) < 8;
        if (scared && me.grab) sim.act(b.id, { a: "drop" });
        const m = b.goal;
        if (m && m.where !== 0) b.goal = null;
        b.think -= 1 / 60;
        if (!b.goal && b.think <= 0) {
          b.think = 0.5;
          const crew = (q) => bots.filter((o) => o.goal === q).length;
          const need = (q) => Math.ceil((q.body.mass() * 9.81 * 1.12) / [0, 560, 380, 300, 270][hands]);
          const left = sim.memories.filter(
            (q) => q.where === 0 && b.known.has(q.home) && crew(q) < need(q) && need(q) <= hands,
          );
          left.sort(
            (x, y) =>
              crew(y) - crew(x) ||
              flat(Object.values(x.body.translation()), b.p) - flat(Object.values(y.body.translation()), b.p),
          );
          b.goal = left[0] ?? null;
          b.path = [];
          b.held = 0;
        }
        const it = b.goal ? Object.values(b.goal.body.translation()) : null;
        let to;
        if (scared) to = porch;
        else if (me.grab) to = outside ? ramp : porch;
        else if (it) to = it;
        else
          to = placed(
            sim.layout.find((r) => !b.known.has(r.room) && r.room !== "kerb") ?? sim.layout[0],
            [0, 0, 4.4],
          );
        // Inside, follow the floor plan; the last stretch through the front door is straight.
        b.redo = (b.redo ?? 0) - 1 / 60;
        if (!b.path.length || b.redo <= 0) {
          b.redo = 0.7;
          if (outside)
            b.path =
              to[2] <= 8
                ? Math.abs(b.p[0]) < 0.7
                  ? [door]
                  : [porch, door]
                : b.p[2] < 9.2
                  ? [porch, to]
                  : [to];
          else if (to[2] > 8)
            b.path =
              b.p[2] > 5.9 && Math.abs(b.p[0]) < 1.1 ? [porch] : [...sim.nav.path(b.p, door), door, porch];
          else b.path = [...sim.nav.path(b.p, to)];
        }
        while (b.path.length && flat(b.path[0], b.p) < 0.35) b.path.shift();
        const next = b.path[0];
        const load = me.grab
          ? me.grab.m.body.mass() /
            Math.max(1, bots.filter((o) => sim.players.get(o.id).grab?.m === me.grab.m).length)
          : 0;
        const speed = scared
          ? 4.3
          : (me.grab ? 2.3 : 3.1) *
            (1 - Math.min(0.5, load / 90)) *
            (sim.tiny(me) ? 0.78 : 1) *
            (here === "bathroom" ? 0.75 : 1);
        const close = it && !me.grab && flat(it, b.p) < 1.7;
        let yaw = me.seen.yaw;
        if (next && !close) {
          const d = flat(next, b.p);
          const k = Math.min(1, speed / 60 / d);
          yaw = Math.atan2(-(next[0] - b.p[0]), -(next[2] - b.p[2]));
          b.p = [b.p[0] + (next[0] - b.p[0]) * k, 0, b.p[2] + (next[2] - b.p[2]) * k];
        }
        const ahead = [
          b.p[0] - Math.sin(yaw) * 1.25,
          me.grab && outside ? 1.7 : 1.05,
          b.p[2] - Math.cos(yaw) * 1.25,
        ];
        sim.report(b.id, {
          ...me.seen,
          v: sim.v,
          p: b.p,
          yaw,
          pace: next && !close ? (scared ? 2 : 1) : 0,
          hold: ahead,
          lamp: true,
        });
        if (close && !scared && b.goal)
          sim.act(b.id, { a: "grab", m: b.goal.i, at: [0, b.goal.shape.size[1] * 0.5, 0] });
        if (me.grab) {
          const q = me.grab.m;
          const at = Object.values(q.body.translation());
          b.held = flat(at, b.p) > 2 ? b.held + 1 : 0;
          // At the foot of the ramp a person would walk up it; the bot hands the thing over.
          if (flat(b.p, ramp) < 0.5) {
            sim.act(b.id, { a: "drop" });
            if (flat(at, ramp) < 2.5) sim.show(q, [van[0], van[1] - 0.4, van[2]]);
            b.goal = null;
          }
        }
      }
      sim.step();
      count.stir += sim.stir / 60;
      for (const e of sim.drain()) {
        if (e.e === "caught") count.caught++;
        if (e.e === "terror" && e.on) count.terror++;
        if (e.e === "bump") count.lost += e.lost;
      }
      if (sim.bank >= 40) sim.finish(true);
    }
    const out = {
      won: sim.bank >= 40,
      bank: sim.bank,
      time: sim.t,
      caught: count.caught,
      terror: count.terror,
      lost: count.lost,
      stir: count.stir / sim.t,
      total: sim.memories.reduce((a, m) => a + m.worth, 0),
    };
    sim.free();
    return out;
  };
  process.on("message", (jobs) => {
    for (const [hands, seed] of jobs) process.send({ hands, ...night(hands, seed) });
    process.exit(0);
  });
} else {
  const seeds = Number(process.argv[2] ?? 8);
  const jobs = SIZES.flatMap((n) => Array.from({ length: seeds }, (_, i) => [n, i + 1]));
  const workers = Math.max(1, Math.floor(availableParallelism() / 2));
  const got = [];
  await Promise.all(
    Array.from(
      { length: workers },
      (_, w) =>
        new Promise((done) => {
          const mine = jobs.filter((_, i) => i % workers === w);
          if (!mine.length) return done();
          const child = fork(new URL(import.meta.url));
          child.on("message", (r) => got.push(r));
          child.on("exit", done);
          child.send(mine);
        }),
    ),
  );
  const mean = (list, key) => list.reduce((a, r) => a + Number(r[key]), 0) / list.length;
  for (const n of SIZES) {
    const r = got.filter((g) => g.hands === n);
    console.log(
      `${n} hands: won ${Math.round(mean(r, "won") * 100)}% of ${r.length}, ${mean(r, "bank").toFixed(0)} of ${mean(r, "total").toFixed(0)} winks, ended ${mean(r, "time").toFixed(0)} s, caught ${mean(r, "caught").toFixed(1)}, chipped ${mean(r, "lost").toFixed(0)}, stir ${mean(r, "stir").toFixed(0)}, terrors ${mean(r, "terror").toFixed(1)}`,
    );
  }
}
