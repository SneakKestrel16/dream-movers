import * as THREE from "three";
import { prefs } from "../settings.ts";
import type { LodgerView, MemoryKind, MemoryView, PlayerView, ToolKind, ToolView, V3 } from "../sim/types.ts";
import { Lit } from "./surfaces.ts";

export const TEAM = [0x3f6fae, 0xc4552e, 0x3f8a5a, 0x8a4f9e];
export const TEAM_CSS = TEAM.map((c) => `#${c.toString(16).padStart(6, "0")}`);
const PI = Math.PI;

/** Limbs move in twelve poses a second, like puppets shot frame by frame; bodies glide between. */
const FRAMES = 12;
const ease = (dt: number, rate: number) => 1 - Math.exp(-dt * rate);
const lerpAngle = (a: number, b: number, k: number) => a + (((b - a + PI * 3) % (PI * 2)) - PI) * k;

const part = (root: THREE.Object3D, name: string): THREE.Object3D => {
  const found = root.getObjectByName(name);
  if (!found) throw new Error(`no part ${name}`);
  return found;
};

/** Finds the shining materials in a model and gives this copy its own. */
function glow(root: THREE.Object3D, name: string, color: number, strength: number): THREE.MeshBasicMaterial {
  const material = new THREE.MeshBasicMaterial({
    name,
    color: new THREE.Color(color).multiplyScalar(strength),
  });
  root.traverse((n) => {
    if (n instanceof THREE.Mesh && (n.material as THREE.Material).name === name) {
      n.material = material;
      n.castShadow = false;
    }
  });
  return material;
}

function shadeOf(kind: string): THREE.MeshBasicMaterial["side"] {
  return kind === "both" ? THREE.DoubleSide : THREE.FrontSide;
}

export class Mover {
  readonly root = new THREE.Group();
  readonly lit: Lit;
  readonly lampAt = new THREE.Object3D();
  readonly hand = new THREE.Object3D();
  private readonly model: THREE.Object3D;
  private readonly j: Record<string, THREE.Object3D> = {};
  private readonly lampGlow: THREE.MeshBasicMaterial;
  private readonly balloon: THREE.Object3D;
  readonly tag: THREE.Sprite;
  private phase = Math.random() * 9;
  private poseAt = -1;
  private scale = 1;
  private flip = 0;
  private waveUntil = 0;
  private readonly at = new THREE.Vector3();
  private fresh = true;
  steps = 0;

  constructor(cast: THREE.Object3D, face: number, name: string) {
    this.model = part(cast, "mover").clone(true);
    this.model.traverse((n) => {
      if (n instanceof THREE.Mesh && (n.material as THREE.Material).name === "weave_team") {
        const m = (n.material as THREE.MeshStandardMaterial).clone();
        m.color.setHex(TEAM[face]);
        n.material = m;
      }
    });
    this.lampGlow = glow(this.model, "glow_lamp", 0xffeec8, 8);
    this.lit = new Lit(this.model);
    for (const key of [
      "body",
      "head",
      "eye_l",
      "eye_r",
      "brow_l",
      "brow_r",
      "smile",
      "gasp",
      "arm_l",
      "arm_r",
      "fore_l",
      "fore_r",
      "leg_l",
      "leg_r",
    ])
      this.j[key] = part(this.model, `mover${key}`);
    for (let i = 0; i < 4; i++) part(this.model, `moverface${i}`).visible = i === face;
    this.root.add(this.model);
    this.lampAt.position.set(0, 0.24, 0.3);
    this.j.head.add(this.lampAt);
    this.hand.position.set(-0.2, 0.62, 0.34);
    this.model.add(this.hand);
    this.balloon = balloon(cast, 0xd9402f);
    this.balloon.position.set(0, 1.0, -0.16);
    this.balloon.scale.setScalar(1.5);
    this.model.add(this.balloon);
    this.tag = nameTag(name, TEAM_CSS[face]);
    this.root.add(this.tag);
  }

  wave(until: number): void {
    this.waveUntil = until;
  }

  /** Forget where it was: the room just moved, or it arrived by parcel. */
  snap(): void {
    this.fresh = true;
  }

  update(v: PlayerView, dt: number, time: number, lodger: Lodger, viewer: THREE.Vector3): void {
    const goal = new THREE.Vector3(...v.p);
    this.root.visible = v.state !== "swallowed" && v.state !== "boxed";
    const caught = v.state === "caught";
    if (caught) lodger.grip(goal);
    if (this.fresh || this.at.distanceTo(goal) > 4) this.at.copy(goal);
    this.at.lerp(goal, ease(dt, 16));
    this.root.position.copy(this.at);
    this.root.rotation.y = this.fresh
      ? v.yaw + PI
      : lerpAngle(this.root.rotation.y, v.yaw + PI, ease(dt, 14));
    this.fresh = false;
    this.scale += ((v.tiny ? 0.45 : 1) - this.scale) * ease(dt, 7);
    this.flip += ((v.wrong.includes("flipped") ? 1 : 0) - this.flip) * ease(dt, 6);
    this.model.scale.setScalar(this.scale);
    this.model.rotation.z = this.flip * PI;
    this.model.position.y = this.flip * 1.2 * this.scale;
    const speed = v.pace === 0 ? 0 : v.pace === 1 ? 9 : 13.5;
    const before = Math.floor(this.phase / PI);
    this.phase += dt * speed;
    if (speed && Math.floor(this.phase / PI) !== before) this.steps++;
    const floating = v.state === "floating";
    this.balloon.visible = floating;
    this.lampGlow.color.setHex(0xffeec8).multiplyScalar(v.lamp ? 8 : 0.12);
    this.tag.position.y = 1.55 * this.scale + 0.1;
    this.tag.material.opacity = Math.max(0, Math.min(0.9, 1.6 - viewer.distanceTo(this.at) / 7));

    const frame = Math.floor(time * FRAMES);
    if (frame === this.poseAt) return;
    this.poseAt = frame;
    const { j } = this;
    const shake = (n: number) => Math.sin(frame * 12.9898 + n * 78.233) * 0.02;
    const flail = floating || caught;
    const swing = flail ? 0 : Math.sin(this.phase) * (v.pace === 2 ? 0.85 : v.pace ? 0.55 : 0);
    const kick = (n: number) => Math.sin(time * 11 + n * 1.9) * 0.8;
    j.leg_l.rotation.x = flail ? kick(0) : v.air ? -0.5 : swing;
    j.leg_r.rotation.x = flail ? kick(1) : v.air ? 0.35 : -swing;
    j.body.position.y =
      0.36 -
      (v.crouch ? 0.13 : 0) +
      (v.pace ? Math.abs(Math.cos(this.phase)) * 0.035 : Math.sin(time * 2) * 0.006);
    j.body.rotation.x = (v.pace === 2 ? 0.22 : v.pace ? 0.07 : 0) + (v.crouch ? 0.4 : 0) + shake(1);
    j.body.rotation.z = Math.sin(this.phase) * (v.pace ? 0.06 : 0) + shake(2);
    const holding = v.hold >= 0;
    const armed = v.tool >= 0;
    const reach = -1.35 - v.pitch * 0.7;
    // The model faces +Z, so its working hand is the one the file calls left.
    j.arm_l.rotation.x = flail
      ? -2.2 + kick(2) * 0.6
      : holding
        ? reach
        : armed
          ? -0.95
          : -swing * 0.9 + shake(3);
    j.arm_r.rotation.x = flail ? -2.2 + kick(3) * 0.6 : holding ? reach : swing * 0.9 + shake(4);
    j.arm_l.rotation.z = holding ? 0.18 : -0.1;
    j.arm_r.rotation.z = holding ? -0.18 : 0.1;
    j.fore_l.rotation.x = holding ? -0.2 : armed ? -0.7 : -0.35;
    j.fore_r.rotation.x = holding ? -0.2 : -0.35;
    if (time < this.waveUntil && !holding) {
      j.arm_r.rotation.x = 0;
      j.arm_r.rotation.z = 2.5 + Math.sin(time * 13) * 0.35;
    }
    if (v.sorry) j.arm_r.rotation.x = -1.2 + Math.sin(time * 6) * 0.15; // pats it
    j.head.rotation.x = v.sorry ? 0.45 : -v.pitch * 0.65 - j.body.rotation.x * 0.7;
    j.head.rotation.y = v.wrong.includes("swapped") ? PI : 0;
    j.head.rotation.z = shake(5) + (caught ? Math.sin(time * 14) * 0.2 : 0);
    const blink = (time + this.root.id * 0.7) % 3.7 < 0.12 ? 0.1 : v.state === "ok" ? 1 : 1.35;
    j.eye_l.scale.set(1, blink, 1);
    j.eye_r.scale.set(1, blink, 1);
    // Brows up and mouth open when frightened, down and in when it is heavy.
    const afraid = flail || (lodger.mode === "hunt" && lodger.here.distanceTo(this.at) < 7);
    const strain = holding || v.pace === 2;
    j.gasp.visible = afraid || time < this.waveUntil;
    j.smile.visible = !j.gasp.visible;
    j.smile.scale.set(1, strain ? 0.25 : v.sorry ? -1 : 1, 1);
    j.gasp.scale.setScalar(flail ? 1.1 + 0.2 * Math.sin(time * 17) : 1);
    for (const [side, m] of [
      ["l", 1],
      ["r", -1],
    ] as const) {
      const brow = j[`brow_${side}`];
      brow.userData.y ??= brow.position.y;
      brow.position.y = brow.userData.y + (afraid ? 0.012 : strain ? -0.01 : 0) + shake(7 + m) * 0.12;
      brow.rotation.z = m * (afraid || v.sorry ? 0.34 : strain ? -0.3 : 0.04);
    }
  }
}

export function balloon(cast: THREE.Object3D, color: number): THREE.Object3D {
  const root = part(cast, "balloon").clone(true);
  root.traverse((n) => {
    if (!(n instanceof THREE.Mesh)) return;
    const m = (n.material as THREE.MeshStandardMaterial).clone();
    m.color.setHex(color);
    n.material = m;
  });
  const string = new THREE.Mesh(
    new THREE.CylinderGeometry(0.004, 0.004, 0.45, 5),
    new THREE.MeshBasicMaterial({ color: 0x8a8070 }),
  );
  string.position.y = -0.22;
  const hold = new THREE.Group();
  root.position.y = 0.42;
  string.position.y = 0.2;
  hold.add(root, string);
  hold.userData.lit = new Lit(root);
  return hold;
}

function nameTag(name: string, color: string): THREE.Sprite {
  const canvas = document.createElement("canvas");
  canvas.width = 512;
  canvas.height = 112;
  const c = canvas.getContext("2d")!;
  c.font = "700 58px Fraunces, Georgia, serif";
  c.textAlign = "center";
  c.textBaseline = "middle";
  c.lineWidth = 12;
  c.lineJoin = "round";
  c.strokeStyle = "rgba(12,9,14,.85)";
  c.strokeText(name, 256, 56);
  c.fillStyle = color;
  c.fillText(name, 256, 56);
  c.fillStyle = "rgba(255,246,226,.55)";
  c.fillText(name, 256, 56);
  const map = new THREE.CanvasTexture(canvas);
  map.colorSpace = THREE.SRGBColorSpace;
  const sprite = new THREE.Sprite(
    new THREE.SpriteMaterial({ map, depthWrite: false, transparent: true, toneMapped: false }),
  );
  sprite.material.color.setScalar(0.32); // the picture is exposed for candlelight
  sprite.scale.set(1.1, 0.24, 1);
  return sprite;
}

export class Lodger {
  readonly root = new THREE.Group();
  readonly lit: Lit;
  readonly light = new THREE.SpotLight(0xffb060, 0, 16, 0.72, 0.65, 1.6);
  mode: LodgerView["mode"] = "away";
  private readonly j: Record<string, THREE.Object3D> = {};
  private readonly shade: THREE.MeshBasicMaterial;
  private readonly bulb: THREE.MeshBasicMaterial;
  private readonly hue = new THREE.Color(0xffb060);
  private readonly at = new THREE.Vector3(0, -20, 0);
  private phase = 0;
  private poseAt = -1;
  private arms = 0;
  private fresh = true;
  private flick = 1;
  steps = 0;

  constructor(cast: THREE.Object3D) {
    const model = part(cast, "lodger").clone(true);
    this.shade = glow(model, "glow_shade", 0xffb060, 1);
    this.shade.side = shadeOf("both");
    this.bulb = glow(model, "glow_bulb", 0xffd9a0, 10);
    this.lit = new Lit(model);
    for (const key of [
      "body",
      "neck",
      "head",
      "bulb",
      "jaw",
      "arm_l",
      "arm_r",
      "fore_l",
      "fore_r",
      "leg_l",
      "leg_r",
      "shin_l",
      "shin_r",
    ])
      this.j[key] = part(model, `lodger${key}`);
    this.root.add(model);
    // The lamp in his head shines out ahead of him, and swings when he does.
    this.light.position.set(0, 2.55, 0.12);
    this.light.target.position.set(0, 0.2, 5);
    this.light.shadow.mapSize.setScalar(1024);
    this.light.shadow.camera.near = 0.25;
    this.light.shadow.bias = -0.0004;
    this.light.shadow.normalBias = 0.03;
    this.light.castShadow = true;
    this.root.add(this.light, this.light.target);
    this.root.visible = false;
  }

  snap(): void {
    this.fresh = true;
  }

  /** Where someone he has caught dangles. */
  grip(out: THREE.Vector3): void {
    const y = this.root.rotation.y;
    out.set(this.at.x + Math.sin(y) * 0.78, this.at.y + 1.05, this.at.z + Math.cos(y) * 0.78);
  }

  get face(): THREE.Vector3 {
    return this.j.bulb.getWorldPosition(new THREE.Vector3());
  }

  get here(): THREE.Vector3 {
    return this.at;
  }

  update(v: LodgerView, dt: number, time: number): void {
    this.mode = v.mode;
    const here = v.mode !== "away";
    // The light stays in the scene at zero: removing it would rebuild every shader.
    this.root.position.y = here ? 0 : -30;
    this.root.visible = true;
    if (!here) {
      this.light.intensity = 0;
      return;
    }
    const goal = new THREE.Vector3(v.p[0], v.float * 1.5, v.p[2]);
    if (this.fresh || this.at.distanceTo(goal) > 5) this.at.copy(goal);
    this.at.lerp(goal, ease(dt, 14));
    this.root.position.copy(this.at);
    this.root.rotation.y = this.fresh
      ? v.yaw + PI
      : lerpAngle(this.root.rotation.y, v.yaw + PI, ease(dt, 10));
    this.fresh = false;
    this.root.scale.setScalar(this.root.scale.x + (v.s - this.root.scale.x) * ease(dt, 6));
    const before = Math.floor(this.phase / PI);
    this.phase += dt * v.speed * 2.1;
    if (Math.floor(this.phase / PI) !== before) this.steps++;
    const hunting = v.mode === "hunt" || v.mode === "grab";
    this.hue.lerp(
      new THREE.Color(
        hunting ? 0xff2a12 : v.mode === "listen" ? 0xfff0c0 : v.mode === "stunned" ? 0x88a0ff : 0xffa850,
      ),
      ease(dt, 7),
    );
    const wild = prefs.steady
      ? 1
      : hunting
        ? 0.8 + 0.2 * Math.sin(time * 31) * Math.sin(time * 17)
        : v.mode === "stunned"
          ? Math.sin(time * 40) > 0
            ? 1
            : 0.15
          : 0.94 + 0.06 * Math.sin(time * 9);
    this.flick += (wild - this.flick) * ease(dt, 30);
    const power = this.flick * (v.s < 0.9 ? 0.35 : 1);
    this.shade.color.copy(this.hue).multiplyScalar(0.95 * power);
    this.bulb.color.copy(this.hue).multiplyScalar(13 * power);
    this.light.color.copy(this.hue);
    this.light.intensity = (hunting ? 62 : 36) * power;

    const frame = Math.floor(time * FRAMES);
    if (frame === this.poseAt) return;
    this.poseAt = frame;
    const { j } = this;
    const reach = v.mode === "grab" ? 1 : v.mode === "hunt" ? 0.62 : v.mode === "carry" ? 0.45 : 0;
    this.arms += (reach - this.arms) * 0.35;
    const stride = Math.sin(this.phase);
    const big = Math.min(1, v.speed / 2.4) * 0.62;
    const flail = v.float > 0.05;
    const kick = (n: number) => Math.sin(time * 8 + n * 2.1) * 0.7;
    for (const [side, m] of [
      ["l", 1],
      ["r", -1],
    ] as const) {
      j[`leg_${side}`].rotation.x = flail ? kick(m) : stride * m * big;
      j[`shin_${side}`].rotation.x = flail
        ? 0.6 + kick(m + 1) * 0.5
        : Math.max(0, -Math.cos(this.phase) * m) * big * 1.5;
      j[`arm_${side}`].rotation.x = flail
        ? kick(m + 2) * 1.4
        : -this.arms * 1.65 - stride * m * big * 0.5 * (1 - this.arms);
      j[`arm_${side}`].rotation.z = m * (0.05 + this.arms * 0.1);
      j[`fore_${side}`].rotation.x =
        -0.12 -
        (v.mode === "grab" ? 0.35 : this.arms * 0.25) +
        (v.mode === "hunt" ? Math.sin(time * 12 + m) * 0.18 : 0);
    }
    j.body.rotation.x =
      0.05 + (v.mode === "hunt" ? 0.24 : v.mode === "listen" ? 0.1 : 0) + Math.abs(stride) * 0.03;
    j.body.rotation.z = stride * 0.045 * Math.min(1, v.speed);
    j.body.position.y = 1.15 + Math.abs(Math.cos(this.phase)) * 0.05 * big;
    j.neck.rotation.x = v.mode === "hunt" ? 0.3 : 0.05;
    j.neck.rotation.z = Math.sin(time * 1.3) * 0.08;
    const doubt =
      v.mode === "listen" ? Math.sin(time * 2.2) * 0.55 : v.mode === "roam" ? Math.sin(time * 0.9) * 0.3 : 0;
    j.head.rotation.y = doubt;
    j.head.rotation.z = v.mode === "stunned" ? Math.sin(time * 16) * 0.4 : v.mode === "listen" ? 0.22 : 0;
    // When he has you, the shade tips back and there is a mouth under it.
    j.head.rotation.x = v.mode === "grab" ? -0.85 : 0;
    j.jaw.position.y = v.mode === "grab" ? 0.0 : 0.1;
    j.jaw.scale.setScalar(v.mode === "grab" ? 1.25 + Math.sin(time * 20) * 0.12 : 0.6);
    this.light.target.position.set(Math.sin(doubt) * 5, 0.2, 5);
  }
}

const POP: Partial<Record<MemoryKind, string[]>> = {
  jack: ["lid", "clown"],
  clock: ["pendulum"],
  goldfish: ["fish"],
  phone: ["handset"],
};

/** One memory: springs, pendulums and all. It goes grey as it wears away and shines when aimed at. */
export class Memory {
  readonly root = new THREE.Group();
  readonly lit: Lit;
  readonly kind: MemoryKind;
  private readonly model: THREE.Object3D;
  private readonly parts: Record<string, THREE.Object3D> = {};
  private readonly rest: Record<string, THREE.Vector3> = {};
  private readonly balloons: THREE.Object3D[] = [];
  private readonly fade = { value: 0 };
  private readonly shine = { value: 0 };
  private fresh = true;
  private pop = 0;
  private leaving = 0;
  aimed = false;

  constructor(cast: THREE.Object3D, kind: MemoryKind) {
    this.kind = kind;
    this.model = part(cast, kind).clone(true);
    glow(this.model, "glow_flame", 0xffa040, 10);
    this.lit = new Lit(this.model, true, {
      uniforms: { uFade: this.fade, uShine: this.shine },
      fragmentHead: "uniform float uFade, uShine;",
      fragment: `{
        float grey = dot(outgoingLight, vec3(0.3, 0.59, 0.11));
        outgoingLight = mix(outgoingLight, vec3(grey * 0.9, grey * 0.95, grey * 1.1), uFade * 0.85);
        float rim = pow(1.0 - saturate(dot(geometryNormal, geometryViewDir)), 2.0);
        outgoingLight += vec3(1.0, 0.78, 0.42) * (rim * 0.16 + 0.010) * uShine;
      }`,
    });
    for (const name of POP[kind] ?? []) {
      this.parts[name] = part(this.model, `${kind}${name}`);
      this.rest[name] = this.parts[name].position.clone();
    }
    this.root.add(this.model);
    for (let i = 0; i < 3; i++) {
      const b = balloon(cast, [0xd9402f, 0x3f7fc0, 0xe0a820][i]);
      b.visible = false;
      this.balloons.push(b);
    }
  }

  snap(): void {
    this.fresh = true;
  }

  knock(hard: number): void {
    this.pop = Math.max(this.pop, Math.min(1, hard / 4));
  }

  pack(): void {
    this.leaving = 1;
  }

  addTo(scene: THREE.Object3D): void {
    scene.add(this.root, ...this.balloons);
  }

  update(v: MemoryView, dt: number, time: number, tall: number): void {
    if (this.leaving > 0) {
      // Packed: folds itself up and is gone.
      this.leaving = Math.max(0, this.leaving - dt * 2.2);
      this.root.visible = this.leaving > 0;
      this.root.scale.setScalar(v.s * this.leaving ** 2 * (1 + Math.sin(this.leaving * 9) * 0.15));
      this.root.rotation.y += dt * 9;
      for (const b of this.balloons) b.visible = false;
      return;
    }
    this.root.visible = v.where === 0 || v.where === 3;
    const goal = new THREE.Vector3(...v.p);
    const turn = new THREE.Quaternion(...v.q);
    const far = this.root.position.distanceTo(goal) > 4;
    const k = this.fresh || far || v.where !== 0 ? 1 : ease(dt, 26);
    this.fresh = false;
    this.root.position.lerp(goal, k);
    this.root.quaternion.slerp(turn, k);
    this.root.scale.setScalar(v.s);
    this.fade.value = 1 - v.c;
    this.shine.value += ((this.aimed ? 1 : 0) - this.shine.value) * ease(dt, 14);
    this.pop = Math.max(0, this.pop - dt * (this.kind === "jack" ? 0.45 : 1.4));
    this.balloons.forEach((b, i) => {
      b.visible = v.balloons > i && this.root.visible;
      if (!b.visible) return;
      const a = i * 2.1;
      b.position.set(
        this.root.position.x + Math.cos(a) * 0.1,
        this.root.position.y + tall * v.s * 0.8,
        this.root.position.z + Math.sin(a) * 0.1,
      );
      b.rotation.set(
        Math.sin(time * 1.7 + a) * 0.14 + Math.cos(a) * 0.2,
        0,
        Math.cos(time * 1.3 + a) * 0.14 - Math.sin(a) * 0.2,
      );
    });
    const { parts, rest, pop } = this;
    if (parts.pendulum) parts.pendulum.rotation.z = Math.sin(time * PI) * 0.14;
    if (parts.fish) {
      parts.fish.position.x = rest.fish.x + Math.sin(time * 0.8) * 0.07;
      parts.fish.position.y = rest.fish.y + Math.sin(time * 1.3) * 0.008;
      parts.fish.rotation.y = Math.cos(time * 0.8) * 0.9;
    }
    if (parts.lid) {
      const up = Math.min(1, pop * 3);
      parts.lid.rotation.x = -up * 1.9;
      parts.clown.scale.setScalar(0.3 + up * 0.7);
      parts.clown.position.y = rest.clown.y - 0.12 + up * (0.36 + Math.sin(time * 18) * 0.05 * pop);
      parts.clown.rotation.z = Math.sin(time * 14) * 0.25 * pop;
    }
    if (parts.handset) {
      const ring = time % 23 < 2 ? 1 : 0;
      parts.handset.position.y = rest.handset.y + ring * Math.abs(Math.sin(time * 40)) * 0.012 + pop * 0.08;
      parts.handset.rotation.z = ring * Math.sin(time * 47) * 0.04 + pop * 0.3;
    }
  }
}

/** A tool and the look on its face, which is how you know what it is thinking. */
export class Tool {
  readonly root = new THREE.Group();
  readonly lit: Lit;
  readonly kind: ToolKind;
  readonly model: THREE.Object3D;
  private readonly j: Record<string, THREE.Object3D> = {};
  private readonly rest: Record<string, number> = {};
  private kickBack = 0;
  private temper = 0;

  constructor(cast: THREE.Object3D, kind: ToolKind) {
    this.kind = kind;
    this.model = part(cast, kind).clone(true);
    this.lit = new Lit(this.model, true);
    for (const key of ["eye_l", "eye_r", "brow_l", "brow_r"]) {
      this.j[key] = part(this.model, `${kind}${key}`);
      this.rest[key] = this.j[key].position.y;
    }
    this.root.add(this.model);
  }

  kick(): void {
    this.kickBack = 1;
  }

  update(v: ToolView, dt: number, time: number, using: boolean, sorry: boolean): void {
    this.temper += (v.grudge / 100 - this.temper) * ease(dt, 5);
    this.kickBack = Math.max(0, this.kickBack - dt * 5);
    const cross = this.temper;
    const { j, rest } = this;
    const size = this.kind === "upsy" ? 0.036 : 0.043;
    for (const [side, m] of [
      ["l", 1],
      ["r", -1],
    ] as const) {
      j[`brow_${side}`].rotation.z = m * (0.35 - cross * 1.0) * (sorry ? -0.6 : 1);
      j[`brow_${side}`].position.y = rest[`brow_${side}`] - size * cross * 0.75 + (sorry ? size * 0.4 : 0);
      const blink = (time * 0.9 + rest.eye_l * 40) % 4 < 0.1 ? 0.1 : 1;
      j[`eye_${side}`].scale.set(1, blink * (1 - cross * 0.35), 1);
      j[`eye_${side}`].rotation.y = Math.sin(time * 0.7 + rest.eye_l * 9) * 0.35;
      j[`eye_${side}`].rotation.x = cross * 0.2;
    }
    const buzz = using && this.kind === "gulp" ? 1 : 0;
    const grumble = cross > 0.3 ? cross * 0.006 : 0;
    this.model.position.set(
      (Math.random() - 0.5) * (buzz * 0.008 + grumble),
      (Math.random() - 0.5) * (buzz * 0.008 + grumble),
      -this.kickBack * 0.09,
    );
    this.model.rotation.x = -this.kickBack * 0.25;
    this.model.scale.setScalar(v.full ? 1.12 + Math.sin(time * 7) * 0.03 : 1);
  }
}

/** The box people come back in. It falls out of the sky, thinks for a moment, and opens. */
export class Parcel {
  readonly root: THREE.Object3D;
  readonly lit: Lit;
  private readonly flaps: [THREE.Object3D, THREE.Object3D];
  private from = -99;
  private readonly at = new THREE.Vector3();
  thud = false;

  constructor(cast: THREE.Object3D) {
    this.root = part(cast, "parcel").clone(true);
    this.lit = new Lit(this.root);
    this.flaps = [part(this.root, "parcelflap_l"), part(this.root, "parcelflap_r")];
    this.root.visible = false;
  }

  drop(at: V3, time: number): void {
    this.at.set(...at);
    this.from = time;
    this.root.visible = true;
    this.thud = false;
  }

  /** Out of the way at once, for whoever is climbing out of it. */
  vanish(): void {
    this.from = -99;
  }

  update(time: number): boolean {
    const t = time - this.from;
    if (t > 4.4 || t < 0) {
      this.root.visible = false;
      return false;
    }
    const fall = Math.max(0, 1 - t / 0.75);
    this.root.position.set(this.at.x, this.at.y + 9 * fall * (2 - fall) * (fall > 0 ? 1 : 0), this.at.z);
    const squash = t > 0.75 && t < 1.15 ? Math.sin((t - 0.75) * 7.85) * 0.25 : 0;
    this.root.scale.set(1 + squash * 0.5, 1 - squash, 1 + squash * 0.5);
    const rattle = t > 1.3 && t < 3.2 ? Math.sin(t * 38) * 0.035 * (Math.sin(t * 5) > 0 ? 1 : 0) : 0;
    this.root.rotation.set(rattle, 0.3, rattle * 0.7);
    const open = Math.min(1, Math.max(0, (t - 3.2) * 6));
    this.flaps[0].rotation.z = open * 2.4;
    this.flaps[1].rotation.z = -open * 2.4;
    if (t > 3.7) this.root.scale.multiplyScalar(Math.max(0.01, 1 - (t - 3.7) / 0.7));
    if (t > 0.75 && !this.thud) {
      this.thud = true;
      return true;
    }
    return false;
  }
}
