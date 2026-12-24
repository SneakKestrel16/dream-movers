import type RAPIER from "@dimforge/rapier3d-compat";
import { carried, makeLayout, PITCH, placed, Rng, roomAt, shiftLayout, WANDERERS } from "./layout.ts";
import { Lodger } from "./lodger.ts";
import { Nav } from "./nav.ts";
import { GROUPS, House, type Rapier, shapeBody } from "./physics.ts";
import {
  type Act,
  type GameEvent,
  HANDICAPS,
  type Handicap,
  MEMORY_KINDS,
  type MemoryKind,
  NIGHT,
  type Placement,
  type PlayerState,
  QUOTA,
  type Report,
  type Result,
  type RoomName,
  type RoomShape,
  SIZE,
  type Snapshot,
  type Start,
  type Tally,
  type ThingShape,
  TINY,
  TOOL_KINDS,
  type V3,
} from "./types.ts";

export const DT = 1 / 60;
const REACH = 3.1;
/** Winks are scarcer the more hands there are to carry them. */
const WORTH = [0, 1.35, 1.1, 0.87, 0.87];
/** Four pairs of boots make four times the noise; he would never sleep. */
const HUSH = [0, 1, 0.68, 0.54, 0.45];
const ARMS = [0, 560, 380, 300, 270]; // newtons one pair of arms can pull with

export interface Memory {
  i: number;
  kind: MemoryKind;
  shape: ThingShape;
  body: RAPIER.RigidBody;
  worth: number;
  condition: number;
  scale: number;
  wanted: number;
  /** When a shrinking or growing wears off. */
  reverts: number;
  balloons: number[];
  where: 0 | 1 | 2 | 3;
  home: RoomName;
  homeSpot: V3;
  before: V3;
  resting: number;
  touched: Set<string>;
}

export interface Player {
  id: string;
  seen: Report;
  heard: number;
  state: PlayerState;
  until: number;
  grab: { m: Memory; at: V3 } | null;
  tool: number;
  wrong: Handicap[];
  tinyUntil: number;
  body: RAPIER.RigidBody;
  collider: RAPIER.Collider;
  cooldown: number;
  using: boolean;
  stride: number;
  tally: Tally;
  carrier: string | null;
}

export interface Tool {
  i: number;
  owner: string | null;
  p: V3;
  yaw: number;
  grudge: number;
  belly: Memory | null;
}

const clamp = (v: number, a: number, b: number) => Math.max(a, Math.min(b, v));
export const dist = (a: V3, b: V3) => Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]);
const smooth = (a: number, b: number, v: number) => {
  const t = clamp((v - a) / (b - a), 0, 1);
  return t * t * (3 - 2 * t);
};
const v3 = (v: { x: number; y: number; z: number }): V3 => [v.x, v.y, v.z];

/** Every rule of the night, run by the host alone. Feed it reports and acts; read snapshots and events. */
export class Sim {
  readonly world: RAPIER.World;
  readonly house: House;
  readonly nav: Nav;
  readonly rng: Rng;
  readonly players = new Map<string, Player>();
  readonly memories: Memory[] = [];
  readonly tools: Tool[];
  readonly lodger: Lodger;
  readonly start: Start;
  layout: Placement[];
  v = 1;
  t = 0;
  stir = 0;
  terror = 0;
  bank = 0;
  over = false;
  events: GameEvent[] = [];
  private shiftAt = 0;
  private warned = false;
  private quotaMet = false;
  private readonly packed: Result["packed"] = [];

  readonly R: Rapier;
  private readonly rooms: Record<RoomName, RoomShape>;
  private readonly things: Record<string, ThingShape>;
  readonly seed: number;
  readonly night: number;

  constructor(
    R: Rapier,
    rooms: Record<RoomName, RoomShape>,
    things: Record<string, ThingShape>,
    seed: number,
    night: number,
    ids: string[],
  ) {
    this.R = R;
    this.rooms = rooms;
    this.things = things;
    this.seed = seed;
    this.night = night;
    this.rng = new Rng(seed);
    this.layout = makeLayout(this.rng);
    this.world = new R.World({ x: 0, y: -9.81, z: 0 });
    this.world.timestep = DT;
    this.house = new House(R, this.world, rooms, this.layout);
    this.nav = new Nav(rooms);
    this.nav.arrange(this.layout);
    this.lodger = new Lodger(this);
    this.furnish(ids.length);
    const kerb = this.kerb;
    this.tools = TOOL_KINDS.map((_, i) => ({
      i,
      owner: null,
      p: placed(kerb, rooms.kerb.marks[`tool${i}`]),
      yaw: -1.4,
      grudge: this.rng.range(0, 12),
      belly: null,
    }));
    for (const id of ids) this.join(id);
    this.shiftAt = this.rng.range(70, 95);
    this.start = {
      night,
      seed,
      v: this.v,
      layout: this.layout,
      memories: this.memories.map(({ kind, worth }) => ({ kind, worth })),
    };
  }

  get kerb(): Placement {
    return this.layout.find((p) => p.room === "kerb")!;
  }

  /** What a guest who arrives late needs to know. */
  current(): Start {
    return { ...this.start, v: this.v, layout: this.layout };
  }

  // --- people -------------------------------------------------------------------------------------
  join(id: string): void {
    if (this.players.has(id)) return;
    const at = this.startOf(this.players.size);
    const body = this.world.createRigidBody(
      this.R.RigidBodyDesc.kinematicPositionBased().setTranslation(at[0], at[1] + 0.6, at[2]),
    );
    const collider = this.world.createCollider(
      this.R.ColliderDesc.capsule(SIZE.height / 2 - SIZE.radius, SIZE.radius).setCollisionGroups(
        GROUPS.player,
      ),
      body,
    );
    this.players.set(id, {
      id,
      body,
      collider,
      heard: this.t,
      state: "ok",
      until: 0,
      grab: null,
      tool: -1,
      wrong: [],
      tinyUntil: 0,
      seen: {
        v: this.v,
        p: at,
        yaw: 0,
        pitch: 0,
        pace: 0,
        crouch: false,
        air: false,
        lamp: true,
        hold: null,
        use: false,
        sorry: false,
      },
      cooldown: 0,
      using: false,
      stride: 0,
      carrier: null,
      tally: { packed: 0, broken: 0, caught: 0, backfired: 0, sorry: 0, steps: 0 },
    });
  }

  startOf(i: number): V3 {
    return placed(this.kerb, this.rooms.kerb.marks[`start${i % 4}`]);
  }

  leave(id: string): void {
    const p = this.players.get(id);
    if (!p) return;
    this.untool(p);
    this.world.removeRigidBody(p.body);
    this.players.delete(id);
    for (const q of this.players.values()) if (q.carrier === id) this.release(q);
    if (this.lodger.victim === id) this.lodger.letGo();
  }

  tiny(p: Player): boolean {
    return p.tinyUntil > this.t || p.wrong.includes("tiny");
  }

  report(id: string, r: Report): void {
    const p = this.players.get(id);
    if (!p || r.v !== this.v) return; // a position from before the last shift means nothing now
    p.seen = r;
    p.heard = this.t;
  }

  act(id: string, act: Act): void {
    const p = this.players.get(id);
    if (!p || this.over) return;
    if (act.a === "wave") {
      this.events.push({ e: "wave", who: id, n: act.n });
      return;
    }
    if (p.state !== "ok" && p.state !== "floating") return;
    if (act.a === "drop") p.grab = null;
    else if (act.a === "grab") {
      const m = this.memories[act.m];
      if (m?.where !== 0 || dist(this.worldPoint(m, act.at), this.eye(p)) > REACH + 0.6) return;
      p.grab = { m, at: act.at };
      m.touched.add(id);
      m.body.wakeUp();
    } else if (act.a === "tool") {
      const tool = this.tools[act.i];
      if (!tool || tool.owner || dist(tool.p, p.seen.p) > 3.2) return;
      this.untool(p);
      tool.owner = id;
      p.tool = act.i;
    } else if (act.a === "untool") this.untool(p);
    else if (act.a === "bell") {
      if (this.bank >= QUOTA && dist(placed(this.kerb, this.rooms.kerb.marks.bell), p.seen.p) < 3)
        this.finish(true);
    }
  }

  private untool(p: Player): void {
    const tool = this.tools[p.tool];
    if (!tool) return;
    if (tool.belly) this.spit(p, tool, 2.5);
    tool.owner = null;
    tool.p = [
      p.seen.p[0] - Math.sin(p.seen.yaw) * 0.5,
      p.seen.p[1] + 0.12,
      p.seen.p[2] - Math.cos(p.seen.yaw) * 0.5,
    ];
    tool.yaw = p.seen.yaw;
    p.tool = -1;
  }

  eye(p: Player): V3 {
    const s = this.tiny(p) ? TINY : 1;
    return [p.seen.p[0], p.seen.p[1] + (p.seen.crouch ? SIZE.crouch : SIZE.eye) * s, p.seen.p[2]];
  }

  aim(p: Player): V3 {
    const c = Math.cos(p.seen.pitch);
    return [-Math.sin(p.seen.yaw) * c, Math.sin(p.seen.pitch), -Math.cos(p.seen.yaw) * c];
  }

  // --- memories -----------------------------------------------------------------------------------
  private furnish(hands: number): void {
    const { rng } = this;
    const factor = WORTH[clamp(hands, 1, 4)] * 0.94 ** (this.night - 1);
    const rank = { small: 0, medium: 1, large: 2 };
    const spots: { room: RoomName; at: V3; size: keyof typeof rank }[] = [];
    for (const room of [...WANDERERS, "sleeper"] as RoomName[]) {
      const here = rng.shuffle(this.rooms[room].spawns);
      const count = room === "sleeper" ? 2 : 3;
      // One big thing per room at most, so every room has something a lone mover can carry.
      let big = 0;
      for (const spot of here) {
        if (spots.filter((s) => s.room === room).length >= count) break;
        if (spot.size === "large" && big++ > 0) continue;
        spots.push({ room, ...spot });
      }
    }
    const left = new Map<MemoryKind, number>();
    const large = rng.shuffle(MEMORY_KINDS.filter((k) => this.things[k].size_class === "large"));
    spots.sort((a, b) => rank[b.size] - rank[a.size]);
    let heavy = 0;
    for (const spot of spots) {
      let kind: MemoryKind;
      if (spot.size === "large" && heavy < (hands === 1 ? 2 : 3)) kind = large[heavy++ % large.length];
      else {
        const fits = MEMORY_KINDS.filter(
          (k) => this.things[k].size_class !== "large" && rank[this.things[k].size_class!] <= rank[spot.size],
        );
        const fewest = Math.min(...fits.map((k) => left.get(k) ?? 0));
        kind = rng.pick(fits.filter((k) => (left.get(k) ?? 0) === fewest));
      }
      left.set(kind, (left.get(kind) ?? 0) + 1);
      this.remember(kind, spot.room, spot.at, factor);
    }
  }

  private remember(kind: MemoryKind, home: RoomName, spot: V3, factor: number): void {
    const shape = this.things[kind];
    const at = placed(this.layout.find((p) => p.room === home)!, spot);
    const yaw = this.rng.range(0, 6.28);
    const body = this.world.createRigidBody(
      this.R.RigidBodyDesc.dynamic()
        .setTranslation(at[0], at[1] + 0.05, at[2])
        .setRotation({ x: 0, y: Math.sin(yaw / 2), z: 0, w: Math.cos(yaw / 2) })
        .setLinearDamping(0.15)
        .setAngularDamping(0.6)
        .setCcdEnabled(true),
    );
    shapeBody(this.R, this.world, body, shape, 1, shape.mass!);
    this.memories.push({
      i: this.memories.length,
      kind,
      shape,
      body,
      worth: Math.max(1, Math.round(shape.value! * factor)),
      condition: 1,
      scale: 1,
      wanted: 1,
      reverts: 0,
      balloons: [],
      where: 0,
      home,
      homeSpot: spot,
      before: [0, 0, 0],
      resting: 0,
      touched: new Set(),
    });
  }

  worldPoint(m: Memory, local: V3): V3 {
    const q = m.body.rotation();
    const [x, y, z] = local.map((v) => v * m.scale);
    const tx = 2 * (q.y * z - q.z * y);
    const ty = 2 * (q.z * x - q.x * z);
    const tz = 2 * (q.x * y - q.y * x);
    const t = m.body.translation();
    return [
      t.x + x + q.w * tx + q.y * tz - q.z * ty,
      t.y + y + q.w * ty + q.z * tx - q.x * tz,
      t.z + z + q.w * tz + q.x * ty - q.y * tx,
    ];
  }

  resize(m: Memory, scale: number, time: number): void {
    m.wanted = scale;
    m.reverts = this.t + time;
  }

  /** Takes a memory out of the physics while something else has it. */
  hide(m: Memory, where: 1 | 2 | 3): void {
    m.where = where;
    m.body.setEnabled(false);
    for (const p of this.players.values()) if (p.grab?.m === m) p.grab = null;
  }

  show(m: Memory, at: V3, velocity: V3 = [0, 0, 0]): void {
    m.where = 0;
    m.body.setEnabled(true);
    m.body.setTranslation({ x: at[0], y: at[1], z: at[2] }, true);
    m.body.setLinvel({ x: velocity[0], y: velocity[1], z: velocity[2] }, true);
    m.before = velocity;
    m.resting = 0;
  }

  // --- noise --------------------------------------------------------------------------------------
  /** Everything loud goes through here: it troubles the sleeper and tells the Lodger where to look. */
  noise(at: V3, loud: number, stir = loud * 0.1): void {
    if (roomAt(this.layout, at[0], at[2])?.room === "kerb") return;
    this.stir = Math.min(
      100,
      this.stir + stir * HUSH[clamp(this.players.size, 1, 4)] * (1 + (this.night - 1) * 0.08),
    );
    this.lodger.hear(at, loud);
  }

  // --- one step -----------------------------------------------------------------------------------
  step(): void {
    if (this.over) return;
    this.t += DT;
    // Rapier keeps applying a force until told otherwise.
    for (const m of this.memories) {
      m.body.resetForces(false);
      m.body.resetTorques(false);
    }
    for (const p of this.players.values()) this.person(p);
    for (const p of this.players.values()) this.carry(p);
    for (const m of this.memories) this.float(m);
    this.world.step();
    for (const m of this.memories) this.settle(m);
    this.lodger.step(DT);
    this.sleep();
    if (this.t >= NIGHT) this.finish(this.bank >= QUOTA);
  }

  private person(p: Player): void {
    const { seen } = p;
    if (p.state !== "ok" && this.t > p.until) {
      if (p.state === "caught") this.box(p);
      else if (p.state === "swallowed") this.release(p);
      else {
        if (p.state === "boxed") this.events.push({ e: "unboxed", who: p.id });
        p.state = "ok";
      }
    }
    const s = this.tiny(p) ? TINY : 1;
    p.body.setNextKinematicTranslation({ x: seen.p[0], y: seen.p[1] + (SIZE.height / 2) * s, z: seen.p[2] });
    p.collider.setEnabled(p.state === "ok" || p.state === "floating");
    p.collider.setHalfHeight((SIZE.height / 2 - SIZE.radius) * s);
    p.collider.setRadius(SIZE.radius * s);

    if (seen.pace > 0 && !seen.air && p.state === "ok") {
      p.stride += DT * (seen.pace === 2 ? 3.1 : 1.9);
      if (p.stride > 1) {
        p.stride = 0;
        p.tally.steps++;
        const honk = p.wrong.includes("squeaky") && !seen.crouch;
        if (honk) this.noise(seen.p, 7, 0.35);
        else if (!seen.crouch) this.noise(seen.p, seen.pace === 2 ? 6 : 2.2, seen.pace === 2 ? 0.16 : 0.02);
      }
    }
    const tool = this.tools[p.tool];
    if (tool) {
      tool.p = seen.p;
      if (seen.sorry && tool.grudge > 0) {
        tool.grudge = Math.max(0, tool.grudge - 30 * DT);
        p.tally.sorry += DT;
      }
      const pressed = seen.use && !p.using;
      p.using = seen.use;
      p.cooldown -= DT;
      if (p.state === "ok" || p.state === "floating") this.operate(p, tool, pressed);
    } else p.using = false;
  }

  /** Springs from each pair of hands to the thing they hold. */
  private carry(p: Player): void {
    const { grab } = p;
    if (!grab) return;
    const { m } = grab;
    const target = p.seen.hold;
    if (!target || m.where !== 0 || (p.state !== "ok" && p.state !== "floating")) {
      p.grab = null;
      return;
    }
    const at = this.worldPoint(m, grab.at);
    if (dist(at, this.eye(p)) > REACH + 1.2) {
      p.grab = null;
      return;
    }
    const hands = [...this.players.values()].filter((q) => q.grab?.m === m).length;
    const mass = m.body.mass();
    const vel = v3(m.body.velocityAtPoint({ x: at[0], y: at[1], z: at[2] }));
    const strength = ARMS[clamp(this.players.size, 1, 4)] * (this.tiny(p) ? 0.35 : 1);
    const pull = target.map(
      (v, k) => (mass / hands) * ((v - at[k]) * 95 - vel[k] * 15 + (k === 1 ? 9.81 : 0)),
    );
    const size = Math.hypot(...pull);
    const f = size > strength ? strength / size : 1;
    m.body.addForceAtPoint(
      { x: pull[0] * f, y: pull[1] * f, z: pull[2] * f },
      { x: at[0], y: at[1], z: at[2] },
      true,
    );
    // Held things stop spinning and tend to stay upright.
    const w = m.body.angvel();
    const q = m.body.rotation();
    const up = [2 * (q.x * q.y - q.w * q.z), 1 - 2 * (q.x * q.x + q.z * q.z), 2 * (q.y * q.z + q.w * q.x)];
    const inertia = mass * 0.12 * m.scale * m.scale;
    m.body.addTorque(
      { x: (-up[2] * 26 - w.x * 7) * inertia, y: -w.y * 7 * inertia, z: (up[0] * 26 - w.z * 7) * inertia },
      true,
    );
  }

  private float(m: Memory): void {
    if (m.where !== 0) return;
    m.balloons = m.balloons.filter((until) => {
      if (until > this.t) return true;
      const p = v3(m.body.translation());
      this.events.push({ e: "pop", p });
      this.noise(p, 9, 1.2);
      return false;
    });
    if (m.balloons.length) {
      const at = this.worldPoint(m, [0, m.shape.size[1] * 0.9, 0]);
      const v = m.body.linvel();
      const lift = m.balloons.length * 175 - v.y * m.body.mass() * 1.2;
      m.body.addForceAtPoint(
        { x: -v.x * 3, y: Math.min(lift, m.body.mass() * 13), z: -v.z * 3 },
        { x: at[0], y: at[1], z: at[2] },
        true,
      );
    }
    if (m.reverts && this.t > m.reverts) {
      m.reverts = 0;
      m.wanted = 1;
      this.events.push({ e: "pop", p: v3(m.body.translation()) });
      this.noise(v3(m.body.translation()), 5, 0.5);
    }
    if (Math.abs(m.scale - m.wanted) > 0.005) {
      m.scale += clamp(m.wanted - m.scale, -DT * 2.2, DT * 2.2);
      shapeBody(this.R, this.world, m.body, m.shape, m.scale, m.shape.mass! * m.scale ** 1.8);
    }
  }

  /** After the step: a sudden change of speed is a knock, and knocks wear memories away. */
  private settle(m: Memory): void {
    if (m.where !== 0) return;
    const p = v3(m.body.translation());
    const v = v3(m.body.linvel());
    if (p[1] < -2 || p[1] > 12) {
      const home = placed(this.layout.find((q) => q.room === m.home)!, m.homeSpot);
      this.show(m, [home[0], home[1] + 0.5, home[2]]);
      return;
    }
    const jolt = dist(v, m.before);
    const held = [...this.players.values()].some((q) => q.grab?.m === m);
    m.before = v;
    // Brushing a door frame while carrying is not a knock; dropping it is.
    const soft = held ? 2.7 : 1.9;
    if (jolt > soft && this.t > 2) {
      const hard = jolt - soft;
      const safe = roomAt(this.layout, p[0], p[2])?.room === "kerb";
      const lost = Math.min(m.condition - 0.1, hard * 0.04 * (m.shape.fragile ?? 1) * (safe ? 0.4 : 1));
      if (lost > 0) m.condition -= lost;
      for (const id of m.touched)
        if (lost > 0) this.players.get(id)!.tally.broken += (lost * m.worth) / m.touched.size;
      const weight = Math.sqrt(m.body.mass());
      this.events.push({ e: "bump", m: m.i, p, hard: jolt, lost: Math.max(0, lost) * m.worth });
      this.noise(p, clamp(jolt * weight * 0.7, 3, 22), clamp(jolt * weight * 0.13, 0.2, 7));
      this.lodger.struck(p, jolt * m.body.mass());
    }
    const local = [p[0] - this.kerb.x * PITCH, p[1], p[2] - this.kerb.z * PITCH];
    const cargo = this.rooms.kerb.marks.cargo;
    const a = (8 * Math.PI) / 180; // the van is parked badly
    const [dx, dz] = [local[0] - cargo[0], local[2] - cargo[2]];
    const inside =
      Math.abs(dx * Math.cos(a) - dz * Math.sin(a)) < 1.35 &&
      Math.abs(dx * Math.sin(a) + dz * Math.cos(a)) < 2.0 &&
      local[1] > 0.5 &&
      local[1] < 3;
    m.resting = inside && !held ? m.resting + DT : 0;
    if (m.resting > 0.6) this.pack(m);
  }

  private pack(m: Memory): void {
    const worth = Math.max(1, Math.round(m.worth * m.condition));
    this.bank += worth;
    this.packed.push({ kind: m.kind, worth, condition: m.condition });
    for (const id of m.touched) {
      const tally = this.players.get(id)?.tally;
      if (tally) tally.packed += worth / m.touched.size;
    }
    this.hide(m, 1);
    this.events.push({ e: "packed", m: m.i, worth, bank: this.bank, by: [...m.touched] });
    if (this.bank >= QUOTA && !this.quotaMet) {
      this.quotaMet = true;
      this.events.push({ e: "quota" });
    }
  }

  // --- tools --------------------------------------------------------------------------------------
  private operate(p: Player, tool: Tool, pressed: boolean): void {
    const kind = TOOL_KINDS[tool.i];
    if (kind === "gulp") {
      this.gulp(p, tool, pressed);
      return;
    }
    if (!pressed || p.cooldown > 0) return;
    p.cooldown = kind === "belittler" ? 1.1 : 0.8;
    const from = this.eye(p);
    const to = this.aim(p);
    const hit = this.sight(p, from, to, 11);
    const end: V3 = [from[0] + to[0] * hit.far, from[1] + to[1] * hit.far, from[2] + to[2] * hit.far];
    this.noise(p.seen.p, 7, 0.9);
    if (this.sulks(tool)) {
      p.tally.backfired++;
      const back = kind === "upsy" ? "float" : hit.memory && this.rng.next() < 0.45 ? "grow" : "tiny";
      this.events.push({ e: "zap", tool: tool.i, who: p.id, to: end, hit: back === "grow" });
      this.events.push({ e: "backfire", tool: tool.i, who: p.id, victim: p.id, what: back });
      if (back === "grow") this.resize(hit.memory!, 1.55, 14);
      else if (back === "tiny") p.tinyUntil = this.t + 20;
      else this.lift(p, 5.5);
      tool.grudge *= 0.35; // it feels better now
      return;
    }
    tool.grudge = Math.min(100, tool.grudge + 17);
    this.events.push({
      e: "zap",
      tool: tool.i,
      who: p.id,
      to: end,
      hit: !!(hit.memory || hit.player || hit.lodger),
    });
    if (kind === "belittler") {
      if (hit.memory) this.resize(hit.memory, 0.42, 40);
      if (hit.player) hit.player.tinyUntil = this.t + 20;
      if (hit.lodger) this.lodger.shrink(9);
    } else {
      if (hit.memory && hit.memory.balloons.length < 3) hit.memory.balloons.push(this.t + 28);
      if (hit.player) this.lift(hit.player, 5.5);
      if (hit.lodger) this.lodger.lift(6);
    }
  }

  private lift(p: Player, time: number): void {
    p.state = "floating";
    p.until = this.t + time;
    this.events.push({ e: "float", who: p.id, time });
  }

  /** Whether an insulted tool gets its own back this time. */
  private sulks(tool: Tool): boolean {
    return tool.grudge > 30 && this.rng.next() < (tool.grudge - 18) / 95;
  }

  private gulp(p: Player, tool: Tool, pressed: boolean): void {
    if (tool.belly) {
      if (pressed && p.cooldown <= 0) {
        this.spit(p, tool, 9);
        p.cooldown = 0.7;
      }
      return;
    }
    if (!p.seen.use || p.cooldown > 0) return;
    if (pressed && this.sulks(tool)) {
      p.tally.backfired++;
      p.cooldown = 1.5;
      tool.grudge *= 0.3;
      const mate = [...this.players.values()].find(
        (q) => q !== p && q.state === "ok" && dist(q.seen.p, p.seen.p) < 4.5,
      );
      this.noise(p.seen.p, 10, 1.5);
      if (mate) {
        mate.state = "swallowed";
        mate.until = this.t + 3.2;
        mate.carrier = p.id;
        mate.grab = null;
        this.events.push({ e: "backfire", tool: tool.i, who: p.id, victim: mate.id, what: "swallow" });
      } else {
        const d = this.aim(p);
        this.events.push({ e: "backfire", tool: tool.i, who: p.id, victim: p.id, what: "launch" });
        this.events.push({ e: "push", who: p.id, v: [-d[0] * 8, 4.5, -d[2] * 8] });
      }
      return;
    }
    tool.grudge = Math.min(100, tool.grudge + 5 * DT);
    this.noise(p.seen.p, 9, 1.1 * DT);
    const from = this.eye(p);
    const d = this.aim(p);
    for (const m of this.memories) {
      if (m.where !== 0) continue;
      const at = v3(m.body.worldCom());
      const away = dist(at, from);
      const toward = [at[0] - from[0], at[1] - from[1], at[2] - from[2]];
      const facing = (toward[0] * d[0] + toward[1] * d[1] + toward[2] * d[2]) / (away || 1);
      if (away > 5.5 || facing < 0.86) continue;
      const mass = m.body.mass();
      if (away < 1.35 && mass < 16) {
        tool.belly = m;
        tool.grudge = Math.min(100, tool.grudge + 12);
        m.touched.add(p.id);
        this.hide(m, 2);
        this.events.push({ e: "gulped", who: p.id, m: m.i });
        p.cooldown = 0.5;
        return;
      }
      const pull = Math.min(mass * 26, 330) * (1 - away / 7);
      m.body.addForce(
        {
          x: (-toward[0] / away) * pull,
          y: (-toward[1] / away) * pull + mass * 5,
          z: (-toward[2] / away) * pull,
        },
        true,
      );
    }
    for (const q of this.players.values()) {
      if (q === p || q.state !== "ok") continue;
      const at = q.seen.p;
      const away = dist(at, p.seen.p);
      const facing = ((at[0] - from[0]) * d[0] + (at[2] - from[2]) * d[2]) / (away || 1);
      if (away < 5 && away > 0.9 && facing > 0.85) {
        const k = (11 * DT) / away;
        this.events.push({
          e: "push",
          who: q.id,
          v: [(p.seen.p[0] - at[0]) * k, 0, (p.seen.p[2] - at[2]) * k],
        });
      }
    }
  }

  private spit(p: Player, tool: Tool, speed: number): void {
    const m = tool.belly;
    if (!m) return;
    tool.belly = null;
    const from = this.eye(p);
    const d = this.aim(p);
    // Not through a wall: come out as far ahead as there is room.
    const far = Math.min(1.1, Math.max(0.3, this.clearance(from, d, 2) - 0.45));
    this.show(
      m,
      [
        from[0] + d[0] * far,
        Math.max(0.15, from[1] + d[1] * far - m.shape.size[1] * m.scale * 0.5),
        from[2] + d[2] * far,
      ],
      [d[0] * speed, d[1] * speed + 1, d[2] * speed],
    );
    this.events.push({ e: "spit", who: p.id, p: from });
    this.noise(p.seen.p, 8, 0.8);
  }

  private release(p: Player): void {
    const by = p.carrier ? this.players.get(p.carrier) : undefined;
    p.state = "ok";
    p.carrier = null;
    const d = by ? this.aim(by) : ([0, 0, -1] as V3);
    if (by) this.events.push({ e: "spit", who: by.id, p: this.eye(by) });
    this.events.push({ e: "push", who: p.id, v: [d[0] * 9, 4, d[2] * 9] });
  }

  clearance(from: V3, d: V3, far: number): number {
    const ray = new this.R.Ray({ x: from[0], y: from[1], z: from[2] }, { x: d[0], y: d[1], z: d[2] });
    return this.world.castRay(ray, far, true, undefined, GROUPS.seeHouse)?.timeOfImpact ?? far;
  }

  private sight(
    p: Player,
    from: V3,
    d: V3,
    far: number,
  ): { far: number; memory?: Memory; player?: Player; lodger?: boolean } {
    const ray = new this.R.Ray({ x: from[0], y: from[1], z: from[2] }, { x: d[0], y: d[1], z: d[2] });
    const hit = this.world.castRay(ray, far, true, undefined, GROUPS.seeAll);
    let best: { far: number; memory?: Memory; player?: Player; lodger?: boolean } = {
      far: hit?.timeOfImpact ?? far,
    };
    const body = hit?.collider.parent()?.handle;
    if (body !== undefined) best.memory = this.memories.find((m) => m.where === 0 && m.body.handle === body);
    /** Distance along the ray to an upright post, if it passes within r of it. */
    const post = (at: V3, r: number, h: number): number | null => {
      const t =
        Math.max(0, (at[0] - from[0]) * d[0] + (at[2] - from[2]) * d[2]) /
        Math.max(0.01, d[0] ** 2 + d[2] ** 2);
      const [x, y, z] = [from[0] + d[0] * t, from[1] + d[1] * t, from[2] + d[2] * t];
      return Math.hypot(x - at[0], z - at[2]) < r && y > at[1] - 0.1 && y < at[1] + h ? t : null;
    };
    for (const q of this.players.values()) {
      if (q === p || q.state !== "ok") continue;
      const t = post(q.seen.p, 0.4, 1.3);
      if (t !== null && t < best.far) best = { far: t, player: q };
    }
    if (this.lodger.present) {
      const t = post(this.lodger.p, 0.6, 3.2);
      if (t !== null && t < best.far) best = { far: t, lodger: true };
    }
    return best;
  }

  // --- being caught, and coming back wrong ----------------------------------------------------------
  catch(p: Player): void {
    p.state = "caught";
    p.until = this.t + 2.6;
    p.grab = null;
    p.tally.caught++;
    this.events.push({ e: "caught", who: p.id });
  }

  rescue(p: Player): void {
    p.state = "ok";
    this.events.push({ e: "rescued", who: p.id });
  }

  private box(p: Player): void {
    this.untool(p);
    if (this.lodger.victim === p.id) this.lodger.letGo();
    const spare = HANDICAPS.filter((h) => !p.wrong.includes(h));
    const wrong = spare.length ? this.rng.pick(spare) : null;
    if (wrong) p.wrong.push(wrong);
    p.state = "boxed";
    p.until = this.t + 3.4;
    const parcel = [...this.players.keys()].indexOf(p.id) % 2;
    p.seen = { ...p.seen, p: placed(this.kerb, this.rooms.kerb.marks[`parcel${parcel}`]) };
    this.events.push({ e: "boxed", who: p.id, wrong, parcel });
  }

  // --- the sleeper ----------------------------------------------------------------------------------
  private sleep(): void {
    const floor = 34 * smooth(60, NIGHT, this.t);
    if (this.stir > floor) this.stir = Math.max(floor, this.stir - (this.terror > this.t ? 0 : 0.7) * DT);
    else this.stir += 0.4 * DT;
    if (this.stir >= 99.5 && this.terror < this.t) {
      this.terror = this.t + 26;
      this.events.push({ e: "terror", on: true });
      this.lodger.wake();
    } else if (this.terror && this.t > this.terror) {
      this.terror = 0;
      this.stir = 45;
      this.events.push({ e: "terror", on: false });
    }
    // The house moves when he turns over: sooner and more often the lighter he sleeps.
    const pace = this.terror ? 3.2 : this.stir > 70 ? 1.9 : this.stir > 35 ? 1.25 : 0.7;
    this.shiftAt -= DT * pace;
    if (this.shiftAt < 4 && !this.warned) {
      this.warned = true;
      this.events.push({ e: "warn" });
    }
    if (this.shiftAt <= 0) {
      this.shift();
      this.warned = false;
      this.shiftAt = this.rng.range(65, 100);
    }
  }

  shift(): void {
    const next = shiftLayout(this.layout, this.rng);
    const from = this.layout;
    for (const m of this.memories) {
      if (m.where !== 0) continue;
      const p = v3(m.body.translation());
      const to = carried(from, next, p);
      if (to !== p) m.body.setTranslation({ x: to[0], y: to[1], z: to[2] }, true);
    }
    for (const p of this.players.values()) {
      p.seen = { ...p.seen, p: carried(from, next, p.seen.p), hold: null };
      const at = p.seen.p;
      p.body.setTranslation({ x: at[0], y: at[1] + 0.56, z: at[2] }, false);
    }
    for (const tool of this.tools) if (!tool.owner) tool.p = carried(from, next, tool.p);
    this.lodger.moved(carried(from, next, this.lodger.p));
    this.layout = next;
    this.v++;
    this.house.arrange(next);
    this.nav.arrange(next);
    this.events.push({ e: "shift", v: this.v, layout: next });
  }

  get mood(): number {
    return this.terror ? 1 : smooth(30, 92, this.stir) * 0.85;
  }

  finish(won: boolean): void {
    if (this.over) return;
    this.over = true;
    const tallies = Object.fromEntries([...this.players].map(([id, p]) => [id, p.tally]));
    this.events.push({
      e: "end",
      result: { won, bank: this.bank, night: this.night, clock: this.t, tallies, packed: this.packed },
    });
  }

  // --- telling everyone ----------------------------------------------------------------------------
  drain(): GameEvent[] {
    const out = this.events;
    this.events = [];
    return out;
  }

  snapshot(): Snapshot {
    const r = (v: number) => Math.round(v * 1000) / 1000;
    return {
      t: r(this.t),
      v: this.v,
      clock: r(this.t / NIGHT),
      stir: r(this.stir),
      mood: r(this.mood),
      terror: this.terror > 0,
      bank: this.bank,
      players: [...this.players.values()].map((p) => ({
        id: p.id,
        p: p.seen.p.map(r) as V3,
        yaw: r(p.seen.yaw),
        pitch: r(p.seen.pitch),
        pace: p.seen.pace,
        crouch: p.seen.crouch,
        air: p.seen.air,
        lamp: p.seen.lamp,
        state: p.state,
        tool: p.tool,
        hold: p.grab?.m.i ?? -1,
        tiny: this.tiny(p),
        wrong: p.wrong,
        using: p.using,
        sorry: p.seen.sorry && p.tool >= 0,
      })),
      memories: this.memories.map((m) => {
        const p = m.body.translation();
        const q = m.body.rotation();
        const at: V3 = m.where === 3 ? this.lodger.hands() : [r(p.x), r(p.y), r(p.z)];
        return {
          i: m.i,
          p: at,
          q: [r(q.x), r(q.y), r(q.z), r(q.w)],
          s: r(m.scale),
          c: r(m.condition),
          balloons: m.balloons.length,
          where: m.where,
        };
      }),
      tools: this.tools.map((t) => ({
        p: t.p.map(r) as V3,
        yaw: r(t.yaw),
        owner: t.owner,
        grudge: Math.round(t.grudge),
        full: !!t.belly,
      })),
      lodger: this.lodger.view(),
    };
  }

  free(): void {
    this.world.free();
  }
}
