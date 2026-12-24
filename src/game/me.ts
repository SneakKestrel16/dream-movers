import type RAPIER from "@dimforge/rapier3d-compat";
import { carried, placed, roomAt } from "../sim/layout.ts";
import { GROUPS, House, type Rapier, shapeBody } from "../sim/physics.ts";
import {
  type Handicap,
  type MemoryView,
  type Placement,
  type PlayerState,
  type Report,
  type RoomName,
  type RoomShape,
  SIZE,
  type Start,
  type ThingShape,
  TINY,
  type V3,
} from "../sim/types.ts";
import type { Input } from "./input.ts";

const WATER = 0.32;

/** This player's own body. Nobody else moves it, so it never waits for the network. */
export class Me {
  p: V3;
  yaw = 0;
  pitch = 0;
  crouch = false;
  lamp = true;
  air = false;
  pace = 0;
  breath = 1;
  winded = false;
  state: PlayerState = "ok";
  tiny = false;
  wrong: Handicap[] = [];
  /** 1 full size, TINY when small; eased, so shrinking is something you see happen. */
  scale = 1;
  v: number;
  layout: Placement[];
  load = 0;
  held: { m: number; at: V3; far: number; since: number } | null = null;
  wet = false;
  landed = 0;
  readonly world: RAPIER.World;
  private readonly house: House;
  private readonly R: Rapier;
  private readonly things: Record<string, ThingShape>;
  private readonly body: RAPIER.RigidBody;
  private readonly collider: RAPIER.Collider;
  private readonly walker: RAPIER.KinematicCharacterController;
  private readonly memories: { body: RAPIER.RigidBody; kind: string; scale: number }[] = [];
  private vel: V3 = [0, 0, 0];
  private shove: V3 = [0, 0, 0];
  private grounded = false;
  private coyote = 0;
  private eyeAt = SIZE.eye;

  constructor(
    R: Rapier,
    rooms: Record<RoomName, RoomShape>,
    things: Record<string, ThingShape>,
    start: Start,
    place: number,
  ) {
    this.R = R;
    this.things = things;
    this.v = start.v;
    this.layout = start.layout;
    this.world = new R.World({ x: 0, y: 0, z: 0 });
    this.house = new House(R, this.world, rooms, start.layout);
    this.p = placed(start.layout.find((q) => q.room === "kerb")!, rooms.kerb.marks[`start${place % 4}`]);
    for (const { kind } of start.memories) {
      const body = this.world.createRigidBody(R.RigidBodyDesc.kinematicPositionBased());
      shapeBody(R, this.world, body, things[kind], 1, 1);
      this.memories.push({ body, kind, scale: 1 });
    }
    this.body = this.world.createRigidBody(R.RigidBodyDesc.kinematicPositionBased());
    this.collider = this.world.createCollider(
      R.ColliderDesc.capsule(SIZE.height / 2 - SIZE.radius, SIZE.radius).setCollisionGroups(GROUPS.player),
      this.body,
    );
    this.walker = this.world.createCharacterController(0.015);
    this.walker.enableAutostep(0.28, 0.12, false);
    this.walker.enableSnapToGround(0.22);
    this.walker.setMaxSlopeClimbAngle((50 * Math.PI) / 180);
    this.walker.setMinSlopeSlideAngle((55 * Math.PI) / 180);
    this.world.step();
  }

  get flipped(): boolean {
    return this.wrong.includes("flipped");
  }

  get eye(): V3 {
    return [this.p[0], this.p[1] + this.eyeAt * this.scale, this.p[2]];
  }

  get aim(): V3 {
    const c = Math.cos(this.pitch);
    return [-Math.sin(this.yaw) * c, Math.sin(this.pitch), -Math.cos(this.yaw) * c];
  }

  /** The host moved the rooms: go along with whichever one we are in. */
  shift(v: number, layout: Placement[]): void {
    this.p = carried(this.layout, layout, this.p);
    this.layout = layout;
    this.v = v;
    this.house.arrange(layout);
    this.world.step();
  }

  push(v: V3): void {
    this.shove = [this.shove[0] + v[0], this.shove[1], this.shove[2] + v[2]];
    if (v[1] > 0) {
      this.vel[1] = Math.max(this.vel[1], v[1]);
      this.grounded = false;
    }
  }

  teleport(p: V3, yaw = this.yaw): void {
    this.p = [...p];
    this.vel = [0, 0, 0];
    this.shove = [0, 0, 0];
    this.yaw = yaw;
    this.held = null;
  }

  /** Copies of the memories, so we bump into them and can point at them. */
  sync(list: MemoryView[]): void {
    for (const view of list) {
      const m = this.memories[view.i];
      m.body.setEnabled(view.where === 0);
      if (view.where !== 0) continue;
      if (Math.abs(m.scale - view.s) > 0.02) {
        m.scale = view.s;
        shapeBody(this.R, this.world, m.body, this.things[m.kind], view.s, 1);
      }
      m.body.setTranslation({ x: view.p[0], y: view.p[1], z: view.p[2] }, false);
      m.body.setRotation({ x: view.q[0], y: view.q[1], z: view.q[2], w: view.q[3] }, false);
    }
  }

  look(input: Input): void {
    // Upside down, the mouse still does what your eyes expect.
    const way = this.flipped ? -1 : 1;
    const k = 0.0022 * input.sensitivity;
    this.yaw -= input.dx * k * way;
    this.pitch = Math.max(-1.5, Math.min(1.5, this.pitch - input.dy * k * way * (input.invert ? -1 : 1)));
  }

  move(input: Input | null, dt: number): void {
    const size = this.tiny ? TINY : 1;
    this.scale += Math.max(-dt * 1.8, Math.min(dt * 1.8, size - this.scale));
    const s = this.scale;
    this.collider.setHalfHeight((SIZE.height / 2 - SIZE.radius) * s);
    this.collider.setRadius(SIZE.radius * s);

    const swapped = this.wrong.includes("swapped") ? -1 : 1;
    let side =
      (input?.axis(["KeyA", "ArrowLeft"], ["KeyD", "ArrowRight"]) ?? 0) * swapped * (this.flipped ? -1 : 1);
    let ahead = (input?.axis(["KeyS", "ArrowDown"], ["KeyW", "ArrowUp"]) ?? 0) * swapped;
    const n = Math.hypot(side, ahead) || 1;
    side /= n;
    ahead /= n;
    this.crouch = input?.held("KeyC", "ControlLeft") ?? false;
    const going = side !== 0 || ahead !== 0;
    const run = going && !this.crouch && !this.winded && (input?.held("ShiftLeft") ?? false);
    this.breath = Math.max(0, Math.min(1, this.breath + dt * (run ? -0.15 : 0.12)));
    if (this.breath === 0) this.winded = true;
    else if (this.breath > 0.35) this.winded = false;

    const here = roomAt(this.layout, this.p[0], this.p[2]);
    this.wet = here?.room === "bathroom" && this.p[1] < WATER;
    const speed =
      (this.crouch ? 1.45 : run ? 4.5 : 2.9) *
      (this.tiny ? 0.78 : 1) *
      (this.wet ? 0.72 : 1) *
      (1 - Math.min(0.5, this.load / 90)) *
      (this.state === "floating" ? 0.45 : 1);
    const [c, n2] = [Math.cos(this.yaw), Math.sin(this.yaw)];
    const wish = [(side * c - ahead * n2) * speed, (-side * n2 - ahead * c) * speed];
    const grip = 1 - Math.exp(-dt * (this.grounded ? 13 : 3.2));
    this.vel[0] += (wish[0] - this.vel[0]) * grip;
    this.vel[2] += (wish[1] - this.vel[2]) * grip;

    this.coyote = this.grounded ? 0.1 : this.coyote - dt;
    if (this.state === "floating") this.vel[1] += (1.5 - this.vel[1]) * (1 - Math.exp(-dt * 2.5));
    else if (input?.hit("Space") && this.coyote > 0) {
      this.vel[1] = 4.3 * Math.sqrt(s) * (this.load > 20 ? 0.6 : 1);
      this.coyote = 0;
      this.grounded = false;
    } else this.vel[1] = this.grounded ? -0.6 : Math.max(-14, this.vel[1] - 11.5 * dt);

    const half = (SIZE.height / 2) * s;
    this.body.setTranslation({ x: this.p[0], y: this.p[1] + half, z: this.p[2] }, false);
    // Nothing here falls or bounces, but rays and bumps only find things where the last step left them.
    this.world.timestep = Math.max(1e-3, dt);
    this.world.step();
    const mine = this.held ? this.memories[this.held.m]?.body.handle : -1;
    this.walker.computeColliderMovement(
      this.collider,
      { x: (this.vel[0] + this.shove[0]) * dt, y: this.vel[1] * dt, z: (this.vel[2] + this.shove[2]) * dt },
      undefined,
      GROUPS.player,
      (other) => other.parent()?.handle !== mine,
    );
    const by = this.walker.computedMovement();
    const fell = this.vel[1];
    const was = this.grounded;
    this.grounded = this.walker.computedGrounded() && this.vel[1] <= 0.01;
    this.landed = this.grounded && !was && fell < -3 ? -fell : 0;
    if (Math.abs(by.y) < 1e-4 && this.vel[1] > 0.5) this.vel[1] = 0; // bumped a ceiling
    this.p = [this.p[0] + by.x, this.p[1] + by.y, this.p[2] + by.z];
    const fade = Math.exp(-dt * (this.grounded ? 5 : 1.2));
    this.shove = [this.shove[0] * fade, 0, this.shove[2] * fade];
    if (this.p[1] < -4) this.p = [0, 0.5, 12];
    this.air = !this.grounded;
    this.pace = !going || Math.hypot(by.x, by.z) < 0.2 * dt ? 0 : run ? 2 : 1;
    // Upside down you walk on your hands, so your eyes are near the floor.
    const eye = this.flipped ? 0.34 : this.crouch ? SIZE.crouch : SIZE.eye;
    this.eyeAt += (eye - this.eyeAt) * (1 - Math.exp(-dt * 12));
  }

  /** What the crosshair is on: a memory, where on it, and how far. */
  point(far: number): { far: number; hit: { m: number; at: V3 } | null } {
    const [e, d] = [this.eye, this.aim];
    const ray = new this.R.Ray({ x: e[0], y: e[1], z: e[2] }, { x: d[0], y: d[1], z: d[2] });
    const hit = this.world.castRay(ray, far, true, undefined, GROUPS.seeAll);
    if (!hit) return { far, hit: null };
    const body = hit.collider.parent();
    const m = this.memories.findIndex((q) => q.body.handle === body?.handle);
    if (m < 0 || !body) return { far: hit.timeOfImpact, hit: null };
    const t = hit.timeOfImpact;
    const at = body.translation();
    const q = body.rotation();
    const [x, y, z] = [e[0] + d[0] * t - at.x, e[1] + d[1] * t - at.y, e[2] + d[2] * t - at.z];
    // Turn into the thing's own space, and undo its size.
    const [tx, ty, tz] = [2 * (-q.y * z + q.z * y), 2 * (-q.z * x + q.x * z), 2 * (-q.x * y + q.y * x)];
    const k = 1 / this.memories[m].scale;
    return {
      far: t,
      hit: {
        m,
        at: [
          (x + q.w * tx - q.y * tz + q.z * ty) * k,
          (y + q.w * ty - q.z * tx + q.x * tz) * k,
          (z + q.w * tz - q.x * ty + q.y * tx) * k,
        ],
      },
    };
  }

  get hold(): V3 | null {
    if (!this.held) return null;
    const [e, d] = [this.eye, this.aim];
    return [e[0] + d[0] * this.held.far, e[1] + d[1] * this.held.far, e[2] + d[2] * this.held.far];
  }

  report(use: boolean, sorry: boolean): Report {
    const r = (v: number) => Math.round(v * 1000) / 1000;
    return {
      v: this.v,
      p: this.p.map(r) as V3,
      yaw: r(this.yaw),
      pitch: r(this.pitch),
      pace: this.pace,
      crouch: this.crouch,
      air: this.air,
      lamp: this.lamp,
      hold: (this.hold?.map(r) as V3) ?? null,
      use,
      sorry,
    };
  }

  free(): void {
    this.world.free();
  }
}
