import { cellOf, placed, roomAt } from "./layout.ts";
import { dist, type Memory, type Player, type Sim } from "./sim.ts";
import type { LodgerMode, LodgerView, V3 } from "./types.ts";

const EYE = 2.7;
const REST = 35; // seconds between catches
const GIVE_UP = 9; // seconds of peace for whoever shakes him off
const flat = (a: V3, b: V3) => Math.hypot(a[0] - b[0], a[2] - b[2]);
const turnTo = (from: number, to: number, by: number) => {
  const d = ((to - from + Math.PI * 3) % (Math.PI * 2)) - Math.PI;
  return from + Math.max(-by, Math.min(by, d));
};

/**
 * He has lived in this dream longer than you have. He hears what is moved, sees what his lamp
 * lights, and puts things back. He does not go outside.
 */
export class Lodger {
  p: V3 = [0, -20, 0];
  yaw = 0;
  mode: LodgerMode = "away";
  victim: string | null = null;
  private path: V3[] = [];
  private speed = 0;
  private until = 0;
  private think = 0;
  private small = 0;
  private lifted = 0;
  private lost: V3 | null = null;
  private lostFor = 0;
  private armful: Memory | null = null;
  private patience = 0;
  private wakeAt = 150;

  private readonly sim: Sim;

  constructor(sim: Sim) {
    this.sim = sim;
  }

  get present(): boolean {
    return this.mode !== "away";
  }

  wake(): void {
    if (this.present) return;
    const { sim } = this;
    const people = [...sim.players.values()];
    // Whichever room is emptiest: he should be met, not materialise.
    const rooms = sim.layout.filter((p) => p.room !== "kerb" && p.room !== "sleeper");
    const far = rooms
      .map((r) => ({
        at: placed(r, [0, 0, 0]),
        near: Math.min(99, ...people.map((p) => flat(p.seen.p, placed(r, [0, 0, 0])))),
      }))
      .sort((a, b) => b.near - a.near)[0];
    this.p = sim.nav.point(sim.nav.nearest(far.at[0], far.at[2]));
    this.go("roam");
    sim.events.push({ e: "lodger", what: "wake" });
  }

  hear(at: V3, loud: number): void {
    const { sim } = this;
    if (!this.present || this.mode === "grab" || this.mode === "stunned" || this.mode === "hunt") return;
    if (flat(at, this.p) > loud * 1.7) return;
    if (this.mode === "listen" && this.lost && flat(this.lost, at) < 2) return;
    this.putDown();
    this.lost = at;
    this.go("listen");
    this.path = sim.nav.path(this.p, at);
    sim.events.push({ e: "lodger", what: "hear" });
  }

  /** Something heavy landed near him; on him, if it was close enough. */
  struck(at: V3, force: number): void {
    if (!this.present || this.mode === "stunned" || flat(at, this.p) > 0.95 || at[1] > 3.2 || force < 28)
      return;
    this.stun(3.5);
  }

  private stun(time: number): void {
    this.freeVictim();
    this.putDown();
    this.go("stunned");
    this.until = this.sim.t + time;
    this.sim.events.push({ e: "lodger", what: "stun" });
  }

  shrink(time: number): void {
    this.freeVictim();
    this.small = this.sim.t + time;
    if (this.mode === "grab" || this.mode === "hunt") this.go("roam");
  }

  lift(time: number): void {
    this.lifted = this.sim.t + time;
    this.stun(time);
  }

  private freeVictim(): void {
    const p = this.victim ? this.sim.players.get(this.victim) : undefined;
    this.victim = null;
    if (p?.state === "caught") this.sim.rescue(p);
  }

  letGo(): void {
    this.victim = null;
    // One parcel sent, he is satisfied for a while and goes back to his rounds.
    this.patience = this.sim.t + REST;
    this.go("roam");
  }

  moved(to: V3): void {
    if (!this.present) return;
    this.p = to;
    this.path = [];
    this.lost = null;
    if (this.mode === "listen") this.go("roam");
  }

  hands(): V3 {
    return [this.p[0] - Math.sin(this.yaw) * 0.5, 1.0, this.p[2] - Math.cos(this.yaw) * 0.5];
  }

  private putDown(): void {
    const m = this.armful;
    this.armful = null;
    if (m) this.sim.show(m, this.hands());
  }

  private go(mode: LodgerMode): void {
    this.mode = mode;
    this.path = [];
    this.think = 0;
  }

  /** Can his lamp find this one? Crouching in the dark halves how far he sees. */
  private sees(p: Player): boolean {
    const { sim } = this;
    if (p.state !== "ok" || roomAt(sim.layout, p.seen.p[0], p.seen.p[2])?.room === "kerb") return false;
    const d = flat(p.seen.p, this.p);
    const hidden = p.seen.crouch && !p.seen.lamp;
    const far =
      (this.mode === "hunt" ? 13 : 9.5) * (hidden ? 0.4 : p.seen.lamp ? 1 : 0.75) * (sim.tiny(p) ? 0.7 : 1);
    if (d > far) return false;
    const facing =
      (-(p.seen.p[0] - this.p[0]) * Math.sin(this.yaw) - (p.seen.p[2] - this.p[2]) * Math.cos(this.yaw)) /
      (d || 1);
    if (d > 1.4 && facing < 0.45) return false;
    const eye: V3 = [this.p[0], EYE, this.p[2]];
    const to = sim.eye(p);
    const far3 = dist(eye, to);
    return (
      sim.clearance(eye, [(to[0] - eye[0]) / far3, (to[1] - eye[1]) / far3, (to[2] - eye[2]) / far3], far3) >=
      far3 - 0.15
    );
  }

  step(dt: number): void {
    const { sim } = this;
    if (!this.present) {
      if (sim.stir > 36 || sim.t > this.wakeAt) this.wake();
      return;
    }
    this.speed = 0;
    this.think -= dt;
    if (this.mode === "stunned") {
      if (sim.t > this.until) this.go("roam");
      return;
    }
    if (this.mode === "grab") {
      const p = this.victim ? sim.players.get(this.victim) : undefined;
      if (p?.state !== "caught") this.letGo();
      return;
    }
    const harmless = this.small > sim.t;
    if (!harmless && sim.t > this.patience && this.think <= 0) {
      this.think = 0.12;
      const prey = [...sim.players.values()]
        .filter((p) => this.sees(p))
        .sort((a, b) => flat(a.seen.p, this.p) - flat(b.seen.p, this.p))[0];
      if (prey) {
        if (this.mode !== "hunt") {
          this.putDown();
          sim.events.push({ e: "seen", who: prey.id });
        }
        this.mode = "hunt";
        this.victim = prey.id;
        this.lost = prey.seen.p;
        this.lostFor = 0;
        this.path = sim.nav.path(this.p, prey.seen.p);
      } else if (this.mode === "hunt") {
        this.lostFor += 0.12;
        // For a moment he follows even without seeing, or a door frame would save you every time.
        const p = this.victim ? sim.players.get(this.victim) : undefined;
        if (p && this.lostFor < 1.0) this.lost = p.seen.p;
        if (this.lost) this.path = sim.nav.path(this.p, this.lost);
        if (this.lostFor > 5 || !this.path.length) {
          this.victim = null;
          this.patience = sim.t + GIVE_UP;
          this.go("roam");
        }
      }
    }
    const angry = sim.terror > 0 ? 1.18 : 1;
    const crowd = [0, 0.86, 0.94, 1, 1][Math.min(4, sim.players.size)];
    const pace = { roam: 1.35, listen: 2.5, hunt: 3.75, carry: 1.6 }[this.mode as "roam"] ?? 0;
    this.walk(dt, pace * angry * crowd * (harmless ? 0.7 : 1) * (1 + (sim.night - 1) * 0.03));

    if (this.mode === "hunt") {
      const p = this.victim ? sim.players.get(this.victim) : undefined;
      if (p?.state === "ok" && dist(p.seen.p, this.p) < 1.05 && !harmless) {
        this.go("grab");
        this.yaw = Math.atan2(-(p.seen.p[0] - this.p[0]), -(p.seen.p[2] - this.p[2]));
        sim.catch(p);
      }
    } else if (!this.path.length) this.arrive();
  }

  private arrive(): void {
    const { sim } = this;
    if (this.mode === "carry") {
      const m = this.armful;
      this.putDown();
      if (m) sim.events.push({ e: "lodger", what: "tidy" });
      this.go("roam");
      return;
    }
    if (this.mode === "listen") {
      // Look about for a while before giving up.
      this.lostFor += 1 / 60;
      this.yaw += Math.sin(sim.t * 1.7) * 0.02;
      if (this.lostFor > 2.4) {
        this.lostFor = 0;
        this.go("roam");
      }
      return;
    }
    const strays = sim.memories.filter((m) => {
      if (m.where !== 0 || m.body.mass() > 20 || [...sim.players.values()].some((p) => p.grab?.m === m))
        return false;
      const at = m.body.translation();
      const room = roomAt(sim.layout, at.x, at.z)?.room;
      return room !== m.home && room !== "kerb" && Math.hypot(at.x - this.p[0], at.z - this.p[2]) < 9;
    });
    const stray = strays[0];
    if (stray) {
      const at = stray.body.translation();
      if (Math.hypot(at.x - this.p[0], at.z - this.p[2]) < 1.6) {
        this.armful = stray;
        sim.hide(stray, 3);
        this.go("carry");
        const home = sim.layout.find((p) => p.room === stray.home)!;
        this.path = sim.nav.path(this.p, placed(home, stray.homeSpot));
        return;
      }
      this.path = sim.nav.path(this.p, [at.x, 0, at.z]);
      if (this.path.length) return;
    }
    // Otherwise he drifts, more often than not towards somewhere people are.
    const people = [...sim.players.values()].filter((p) => cellOf(p.seen.p[2]) < 1);
    const rooms = sim.layout.filter((p) => p.room !== "kerb");
    const goal =
      people.length && sim.rng.next() < 0.45
        ? roomAt(sim.layout, ...(([x, , z]) => [x, z] as const)(sim.rng.pick(people).seen.p))
        : sim.rng.pick(rooms);
    const at = placed(goal ?? rooms[0], [sim.rng.range(-5, 5), 0, sim.rng.range(-5, 5)]);
    this.path = sim.nav.path(this.p, at);
  }

  private walk(dt: number, pace: number): void {
    const next = this.path[0];
    if (!next) return;
    const d = flat(next, this.p);
    if (d < 0.25) {
      this.path.shift();
      return;
    }
    this.yaw = turnTo(
      this.yaw,
      Math.atan2(-(next[0] - this.p[0]), -(next[2] - this.p[2])),
      dt * (this.mode === "hunt" ? 7 : 3.4),
    );
    const step = Math.min(d, pace * dt);
    this.p = [
      this.p[0] + ((next[0] - this.p[0]) / d) * step,
      0,
      this.p[2] + ((next[2] - this.p[2]) / d) * step,
    ];
    this.speed = pace;
  }

  view(): LodgerView {
    const r = (v: number) => Math.round(v * 1000) / 1000;
    const { t } = this.sim;
    const left = this.lifted - t;
    return {
      p: this.p.map(r) as V3,
      yaw: r(this.yaw),
      mode: this.mode,
      speed: r(this.speed),
      s: this.small > t ? 0.32 : 1,
      float: left > 0 ? r(Math.min(1, left * 1.5, (6 - left) * 1.2)) : 0,
      victim: this.mode === "grab" ? this.victim : null,
    };
  }
}
