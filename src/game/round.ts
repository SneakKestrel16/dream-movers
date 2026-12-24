import * as THREE from "three";
import type { Loop, Sound } from "../audio/sound.ts";
import type { Member, Room as Net } from "../net/room.ts";
import { Board } from "../render/board.ts";
import { Lights } from "../render/lights.ts";
import { Particles } from "../render/particles.ts";
import { Lodger, Memory, Mover, Parcel, Tool } from "../render/puppets.ts";
import { type Room, tick } from "../render/rooms.ts";
import { Lit, shared } from "../render/surfaces.ts";
import type { View } from "../render/view.ts";
import { keyFor, prefs } from "../settings.ts";
import { deadEnds, PITCH, roomAt } from "../sim/layout.ts";
import {
  type Act,
  type GameEvent,
  type MemoryKind,
  type Placement,
  type PlayerView,
  QUOTA,
  type Report,
  type Result,
  type Snapshot,
  type Start,
  TOOL_KINDS,
  type V3,
} from "../sim/types.ts";
import { MEMORY_NAMES, TOOL_NAMES, type Ui, WRONGS } from "../ui/ui.ts";
import type { Assets } from "./assets.ts";
import type { Input } from "./input.ts";
import { Me } from "./me.ts";

const REACH = 3.0;
const BUMPS: Record<MemoryKind, Parameters<Sound["play"]>[0]> = {
  photo: "bump_wood",
  trophy: "bump_metal",
  goldfish: "bump_glass",
  globe: "bump_glass",
  phone: "phone",
  cake: "bump_soft",
  jack: "bump_spring",
  postbox: "bump_metal",
  clock: "bump_wood",
  piano: "bump_piano",
  horse: "bump_wood",
};

/** Sounds worth reading: the ones that tell you something. */
const CAPTIONS: Record<string, string> = {
  lodger_step: "heavy footsteps",
  lodger_wake: "a lamp clicks on",
  lodger_hear: "he stops and listens",
  hunt: "a furious buzzing",
  catch: "a lampshade snaps shut",
  stun: "a bulb rattles",
  tidy: "something is put back",
  warn: "the house groans",
  shift: "rooms grind past each other",
  terror: "Mr. Pim screams in his sleep",
  crack: "something chips",
  phone: "a telephone jangles",
  bump_glass: "glass knocks",
  bump_piano: "a piano complains",
  bump_heavy: "something heavy lands",
  grumble: "a tool bites back",
  hoy: "“Hoy!”",
  yelp: "a yelp",
  pop: "a balloon pops",
  thud: "a parcel lands",
  bell: "the bell",
  alarm: "the alarm clock",
};

/** One night, as seen by one player: draws what the host says and moves this player's own body. */
export class Round {
  readonly me: Me;
  onend: (r: Result) => void = () => {};
  paused = false;
  private readonly group = new THREE.Group();
  private readonly movers = new Map<string, Mover>();
  private readonly memories: Memory[];
  private readonly tools: Tool[];
  private readonly lodger: Lodger;
  private readonly lights: Lights;
  private readonly particles = new Particles();
  private readonly parcels: Parcel[];
  private readonly board = new Board();
  private readonly plugs: { root: THREE.Object3D; lit: Lit }[] = [];
  private readonly hands: { root: THREE.Object3D; out: number }[] = [];
  private readonly handLit: Lit[] = [];
  private readonly arms: THREE.Group;
  private readonly hourHand: THREE.Object3D;
  private readonly minuteHand: THREE.Object3D;
  private readonly loops: Record<string, Loop | null> = {};
  private snap: Snapshot | null = null;
  private time = 0;
  private sent = 0;
  private stride = 0;
  private bob = 0;
  private lids = 1;
  private shut = 0;
  private hurt = 0;
  private shake = 0;
  private flicker = 1;
  private snoreAt = 2;
  private tickAt = 0;
  private roll = 0;
  private sway = new THREE.Vector2();
  private boxedUntil = 0;
  private steps = new Map<string, number>();
  private lodgerSteps = 0;
  private terror = false;
  private rippleAt = 0;
  private ripple = 0;
  private lastUse = false;
  private over = false;
  private readonly view: View;
  private readonly assets: Assets;
  private readonly input: Input;
  private readonly sound: Sound;
  private readonly ui: Ui;
  private readonly net: Net;
  private readonly start: Start;
  private readonly send: { report: (r: Report) => void; act: (a: Act) => void; every: number };

  constructor(
    view: View,
    assets: Assets,
    input: Input,
    sound: Sound,
    ui: Ui,
    net: Net,
    start: Start,
    send: { report: (r: Report) => void; act: (a: Act) => void; every: number },
    mates: boolean,
  ) {
    this.view = view;
    this.assets = assets;
    this.input = input;
    this.sound = sound;
    this.ui = ui;
    this.net = net;
    this.start = start;
    this.send = send;
    const place = [...net.members.keys()].indexOf(net.id);
    this.me = new Me(assets.R, assets.shapes, assets.things, start, Math.max(0, place));
    const { cast, rooms } = assets;
    view.scene.clear();
    view.scene.add(this.group);
    this.lights = new Lights(this.group, mates);
    for (const room of Object.values(rooms)) this.group.add(room.group);
    this.memories = start.memories.map(({ kind }) => {
      const m = new Memory(cast, kind);
      m.addTo(this.group);
      return m;
    });
    this.tools = TOOL_KINDS.map((kind) => {
      const t = new Tool(cast, kind);
      this.group.add(t.root);
      return t;
    });
    this.lodger = new Lodger(cast);
    this.parcels = [new Parcel(cast), new Parcel(cast)];
    this.group.add(this.lodger.root, this.particles.points, motes(), ...this.parcels.map((p) => p.root));
    for (let i = 0; i < 12; i++) {
      const root = cast.getObjectByName("plug")!.clone(true);
      this.plugs.push({ root, lit: new Lit(root) });
      this.group.add(root);
    }
    // Two gloves and a tool, held in front of the eyes. The lamp is close, so they are kept from glaring.
    this.arms = new THREE.Group();
    view.camera.add(this.arms);
    view.scene.add(view.camera);
    for (const m of [-1, 1]) {
      const root = cast.getObjectByName("hand")!.clone(true);
      root.scale.set(m, 1, 1);
      this.handLit.push(new Lit(root, true, SOFT));
      root.traverse((n) => (n.castShadow = false));
      this.arms.add(root);
      this.hands.push({ root, out: 0 });
    }
    const black = new THREE.MeshBasicMaterial({ color: 0x0c0a0e });
    const hand = (length: number, width: number) => {
      const pivot = new THREE.Group();
      const bar = new THREE.Mesh(new THREE.BoxGeometry(width, length, 0.02), black);
      bar.position.y = length * 0.42;
      pivot.add(bar);
      return pivot;
    };
    this.hourHand = hand(0.36, 0.06);
    this.minuteHand = hand(0.54, 0.04);
    const dial = new THREE.Group();
    dial.position.set(...assets.shapes.sleeper.marks.clock);
    dial.rotation.y = (-14 * Math.PI) / 180;
    dial.add(this.hourHand, this.minuteHand);
    rooms.sleeper.group.add(dial);
    this.disposables.push(() => dial.removeFromParent());
    const at = assets.shapes.kerb.marks.board;
    this.board.mesh.position.set(at[0], at[1], at[2]);
    this.board.mesh.rotation.set(-0.1, (-24 * Math.PI) / 180, 0, "YXZ");
    this.board.mesh.translateZ(0.055);
    rooms.kerb.group.add(this.board.mesh);
    this.disposables.push(() => this.board.mesh.removeFromParent());
    this.arrange(start.layout);
    sound.walled = (p) => roomAt(this.me.layout, p[0], p[2])?.room !== this.here;
    sound.heard = (name, at) => this.caption(name, at);
    ui.showHud();
  }

  /** Whether leaving now would cost anybody something. */
  get running(): boolean {
    return !this.over;
  }

  /** Writes down what was heard and where it came from. */
  private caption(name: string, at?: V3): void {
    const text = CAPTIONS[name];
    if (!prefs.captions || !text) return;
    if (!at) {
      this.ui.caption(text, "");
      return;
    }
    const [x, z] = [at[0] - this.me.p[0], at[2] - this.me.p[2]];
    const far = Math.hypot(x, z);
    if (far > 20) return;
    const [s, c] = [Math.sin(this.me.yaw), Math.cos(this.me.yaw)];
    const right = (x * c - z * s) * (this.me.flipped ? -1 : 1);
    const turn = Math.round(Math.atan2(right, -x * s - z * c) / (Math.PI / 4));
    this.ui.caption(text, far < 1.2 ? "" : "↑↗→↘↓↙←↖"[(turn + 8) % 8]);
  }

  private readonly disposables: (() => void)[] = [];

  private get here(): string {
    return roomAt(this.me.layout, this.me.p[0], this.me.p[2])?.room ?? "kerb";
  }

  private roomOf(x: number, z: number): Room {
    return this.assets.rooms[roomAt(this.me.layout, x, z)?.room ?? "kerb"];
  }

  private light(lit: Lit, x: number, z: number): void {
    const room = this.roomOf(x, z);
    lit.room = room.light;
    lit.env = room.envMap;
  }

  private arrange(layout: Placement[]): void {
    for (const at of layout)
      this.assets.rooms[at.room].place(at.x * PITCH, at.z * PITCH, (at.turn * Math.PI) / 2);
    const ends = deadEnds(layout);
    this.plugs.forEach(({ root, lit }, i) => {
      root.visible = i < ends.length;
      if (!root.visible) return;
      const { p, yaw } = ends[i];
      root.position.set(...p);
      root.rotation.y = yaw;
      this.light(lit, p[0], p[2]);
    });
  }

  // --- what the host says -----------------------------------------------------------------------------
  onsnap(s: Snapshot): void {
    if (this.snap && s.t < this.snap.t) return; // an old one that took the long way round
    this.snap = s;
    if (s.v !== this.me.v) return; // the shift itself comes by the sure road
    this.me.sync(s.memories);
    const mine = s.players.find((p) => p.id === this.net.id);
    if (mine) {
      this.me.state = mine.state;
      this.me.tiny = mine.tiny;
      this.me.wrong = mine.wrong;
      const { held } = this.me;
      if (held && mine.hold !== held.m && this.time - held.since > 0.6) this.me.held = null;
    }
  }

  private who(id: string): string {
    return id === this.net.id ? "You" : (this.net.members.get(id)?.name ?? "Somebody");
  }

  private placeOf(id: string): V3 {
    if (id === this.net.id) return this.me.eye;
    const p = this.snap?.players.find((q) => q.id === id)?.p ?? [0, -50, 0];
    return [p[0], p[1] + 0.8, p[2]];
  }

  private near(at: V3): number {
    return Math.hypot(at[0] - this.me.p[0], at[1] - this.me.p[1], at[2] - this.me.p[2]);
  }

  onevent(e: GameEvent): void {
    const { sound, ui, particles, me } = this;
    const my = "who" in e && e.who === this.net.id;
    switch (e.e) {
      case "warn":
        sound.play("warn", { volume: 0.85 });
        this.shake = Math.max(this.shake, 0.35);
        break;
      case "shift":
        me.shift(e.v, e.layout);
        this.arrange(e.layout);
        for (const m of this.movers.values()) m.snap();
        for (const m of this.memories) m.snap();
        this.lodger.snap();
        this.shut = 0.32; // it happens while you blink
        this.shake = 0.9;
        sound.play("shift", { volume: 0.95 });
        if (this.here !== "kerb") ui.toast("The dream shifts");
        break;
      case "bump": {
        const kind = this.start.memories[e.m].kind;
        const volume = Math.min(1, 0.25 + e.hard * 0.12);
        const heavy = (this.assets.things[kind].mass ?? 5) > 25;
        sound.play(BUMPS[kind], {
          at: e.p,
          volume,
          rate: kind === "phone" ? 1 : 1 + (4 - Math.min(4, e.hard)) * 0.04,
        });
        if (heavy) sound.play("bump_heavy", { at: e.p, volume });
        this.memories[e.m].knock(e.hard);
        particles.burst(e.p, {
          count: Math.min(14, 3 + e.hard * 2),
          color: 0x9a8f86,
          speed: 0.9,
          life: 1.1,
          size: 0.12,
          spread: 0.2,
        });
        if (e.lost > 0.3) {
          sound.play("crack", { at: e.p, volume: Math.min(0.9, 0.3 + e.lost * 0.15) });
          particles.burst(e.p, {
            count: Math.min(40, 8 + e.lost * 9),
            color: 0xffb648,
            speed: 2.4,
            life: 1.1,
            size: 0.05,
            weight: 3.5,
            bright: 5,
            spread: 0.15,
          });
          if (this.near(e.p) < 9)
            this.number(`-${e.lost < 1 ? e.lost.toFixed(1) : Math.round(e.lost)}`, e.p, false);
        }
        if (heavy && this.near(e.p) < 6) this.shake = Math.max(this.shake, Math.min(0.7, e.hard * 0.09));
        break;
      }
      case "packed": {
        const kind = this.start.memories[e.m].kind;
        const at = this.memories[e.m].root.position.toArray();
        this.memories[e.m].pack();
        sound.play("pack", { volume: 0.9 });
        particles.burst(at, {
          count: 70,
          color: 0xffc860,
          speed: 2.6,
          life: 1.3,
          size: 0.07,
          bright: 6,
          spread: 0.35,
          up: 0.8,
        });
        this.lights.burst([at[0], at[1] + 0.5, at[2]], 0xffc060, 14, 3);
        this.number(`+${e.worth}`, at, true);
        ui.toast(`${MEMORY_NAMES[kind][0]}: ${e.worth} winks`, "good");
        break;
      }
      case "quota":
        sound.play("quota", { volume: 1 });
        ui.toast("Forty winks! Ring the bell by the van to finish, or stay for more", "good");
        break;
      case "zap": {
        const from = my ? this.muzzle() : this.placeOf(e.who);
        this.tools[e.tool].kick();
        const upsy = TOOL_KINDS[e.tool] === "upsy";
        sound.play(upsy ? "inflate" : "zap_shrink", { at: from, volume: 0.8, reach: 4 });
        particles.line(from, e.to, upsy ? 0xff7060 : 0x9fe0a0);
        this.lights.burst(from, upsy ? 0xff8070 : 0xa0ffb0, 9);
        if (e.hit)
          particles.burst(e.to, {
            count: 26,
            color: upsy ? 0xff9a80 : 0xb0ffb8,
            speed: 1.6,
            life: 0.8,
            size: 0.07,
            bright: 5,
            spread: 0.3,
          });
        break;
      }
      case "backfire": {
        const at = this.placeOf(e.victim);
        const name = TOOL_NAMES[TOOL_KINDS[e.tool]][0];
        const mine = e.victim === this.net.id;
        sound.play("grumble", { at: this.placeOf(e.who), volume: 1, reach: 4 });
        particles.burst(at, {
          count: 40,
          color: 0xff5a3c,
          speed: 2,
          life: 0.9,
          size: 0.08,
          bright: 5,
          spread: 0.3,
        });
        if (e.what === "grow") sound.play("zap_grow", { at, volume: 0.8 });
        const how = {
          tiny: "talked itself round:",
          float: "tied the balloon to",
          swallow: "swallowed",
          launch: "blew back at",
          grow: "said something nice instead",
        }[e.what];
        ui.toast(
          e.what === "grow"
            ? `${name} ${how}`
            : `${name} ${how} ${mine ? "you" : this.who(e.victim)}${e.what === "tiny" ? (mine ? " are tiny" : " is tiny") : ""}`,
          mine ? "bad" : "",
        );
        if (mine) this.hurt = 0.5;
        break;
      }
      case "gulped":
        sound.play("gulp", { at: this.placeOf(e.who), volume: 0.9 });
        break;
      case "spit":
        sound.play("spit", { at: e.p, volume: 0.9 });
        this.tools[1].kick();
        break;
      case "push":
        if (my) me.push(e.v);
        break;
      case "float":
        sound.play("inflate", { at: this.placeOf(e.who), volume: 0.8 });
        sound.play("yelp", { at: this.placeOf(e.who), volume: 0.7 });
        break;
      case "pop":
        sound.play("pop", { at: e.p, volume: 0.8 });
        particles.burst(e.p, { count: 14, color: 0xff8070, speed: 2.2, life: 0.5, size: 0.05, bright: 3 });
        break;
      case "lodger": {
        const at = this.lodger.here.toArray();
        if (e.what === "wake") {
          sound.play("lodger_wake", { volume: 0.9 });
          ui.toast("The Lodger is up", "bad");
        } else if (e.what === "hear") sound.play("lodger_hear", { at, volume: 0.9, reach: 5 });
        else if (e.what === "tidy") sound.play("tidy", { at, volume: 0.9, reach: 4 });
        else {
          sound.play("stun", { at, volume: 1, reach: 5 });
          particles.burst([at[0], 2.8, at[2]], {
            count: 40,
            color: 0xa0b8ff,
            speed: 2,
            life: 1,
            size: 0.08,
            bright: 5,
            spread: 0.3,
          });
        }
        break;
      }
      case "seen":
        sound.play("hunt", {
          at: my ? undefined : this.lodger.here.toArray(),
          volume: my ? 0.95 : 0.7,
          reach: 6,
        });
        if (my) {
          this.hurt = 0.6;
          ui.toast("He has seen you", "bad");
        }
        break;
      case "caught":
        sound.play("yelp", { at: this.placeOf(e.who), volume: 0.9 });
        sound.play("catch", { at: my ? undefined : this.placeOf(e.who), volume: 1, reach: 5 });
        if (my) {
          me.held = null;
          this.shake = 1;
          ui.prompt([]);
        } else ui.toast(`He has got ${this.who(e.who)}! Drop something on him`, "bad");
        break;
      case "rescued":
        ui.toast(my ? "Saved!" : `${this.who(e.who)} got away`, "good");
        break;
      case "boxed": {
        const at = this.assets.rooms.kerb.mark(`parcel${e.parcel}`).toArray();
        this.parcels[e.parcel].drop(at, this.time);
        const wrong = e.wrong ? WRONGS[e.wrong] : null;
        if (my) {
          me.teleport([at[0], at[1] + 0.05, at[2]], 0.1);
          me.pitch = 0;
          this.boxedUntil = this.time + 3.3;
          ui.black(
            "Returned to sender",
            wrong
              ? `You came back wrong: ${wrong[0].toLowerCase()}. ${wrong[1][0].toUpperCase()}${wrong[1].slice(1)}.`
              : "There is nothing left to get wrong.",
          );
        } else
          ui.toast(
            `${this.who(e.who)} came back by parcel${wrong ? `: ${wrong[0].toLowerCase()}` : ""}`,
            "bad",
          );
        break;
      }
      case "unboxed":
        sound.play("tear", { at: this.placeOf(e.who), volume: 0.8 });
        if (my) {
          ui.black(null);
          for (const p of this.parcels)
            if (p.root.position.distanceTo(new THREE.Vector3(...me.p)) < 1.5) p.vanish();
        }
        break;
      case "terror":
        this.terror = e.on;
        if (e.on) {
          sound.play("terror", { volume: 0.95 });
          ui.toast("NIGHT TERROR. Get out or get down", "bad");
          this.shake = 1;
        } else ui.toast("He turns over, and settles");
        break;
      case "wave":
        this.movers.get(e.who)?.wave(this.time + 1.6);
        sound.play("hoy", { at: my ? undefined : this.placeOf(e.who), volume: 0.8, reach: 4 });
        break;
      case "end":
        this.over = true;
        sound.play(e.result.won ? "win" : "alarm", { volume: 0.9 });
        if (!e.result.won) setTimeout(() => sound.play("lose", { volume: 0.9 }), 1900);
        this.onend(e.result);
        break;
    }
  }

  private number(text: string, at: V3, gain: boolean): void {
    const p = new THREE.Vector3(...at).setY(at[1] + 0.4).project(this.view.camera);
    if (p.z > 1 || Math.abs(p.x) > 1 || Math.abs(p.y) > 1) return;
    this.ui.number(text, ((p.x + 1) / 2) * innerWidth, ((1 - p.y) / 2) * innerHeight, gain);
  }

  private muzzle(): V3 {
    return this.view.camera.localToWorld(new THREE.Vector3(0.24, -0.18, -0.85)).toArray();
  }

  // --- one frame ----------------------------------------------------------------------------------------
  frame(dt: number): void {
    this.time += dt;
    tick(this.time);
    const { snap, me } = this;
    const input = this.paused || this.over ? null : this.input;
    if (input) this.control(input);
    if (input) me.look(input);
    const loose = me.state === "ok" || me.state === "floating";
    if (loose) me.move(input, dt);
    const using = !!input?.held("Mouse2") && loose;
    this.sent += dt;
    if (this.sent >= this.send.every || using !== this.lastUse) {
      this.sent = 0;
      this.lastUse = using;
      this.send.report(me.report(using, !!input?.held("KeyR")));
    }
    if (snap) this.draw(snap, dt);
    this.look(dt);
    this.lights.update(dt);
    this.hear(dt);
    this.view.render(dt);
  }

  private control(input: Input): void {
    const { me, snap } = this;
    if (!snap) return;
    if (input.hit("KeyF")) {
      me.lamp = !me.lamp;
      this.sound.play("tick", { volume: 0.7 });
    }
    if (input.hit("KeyG")) this.send.act({ a: "wave", n: 0 });
    const mine = snap.players.find((p) => p.id === this.net.id);
    const loose = me.state === "ok" || me.state === "floating";
    const aim = loose && !me.held ? me.point(REACH) : null;
    const target = aim?.hit ?? null;
    for (const [i, m] of this.memories.entries()) m.aimed = target?.m === i;
    if (me.held) {
      me.held.far = Math.max(0.85, Math.min(2.5, me.held.far - input.wheel * 0.16));
      if (!input.held("Mouse0") || !loose) {
        me.held = null;
        this.send.act({ a: "drop" });
        this.sound.play("cloth", { volume: 0.5 });
      }
    } else if (target && input.hit("Mouse0")) {
      me.held = { m: target.m, at: target.at, far: Math.max(1.0, Math.min(2.4, aim!.far)), since: this.time };
      this.send.report(me.report(false, false)); // so the host judges the reach from where we stand
      this.send.act({ a: "grab", m: target.m, at: target.at });
      this.sound.play("cloth", { volume: 0.8 });
    }
    if (!me.held) input.release("Mouse0"); // it was taken from us, or there was nothing there
    // Things to press E on: tools lying about, and the bell.
    const [eye, dir] = [me.eye, me.aim];
    const facing = (at: V3, far: number) => {
      const to = at.map((v, i) => v - eye[i]);
      const d = Math.hypot(...to);
      return d < far && (to[0] * dir[0] + to[1] * dir[1] + to[2] * dir[2]) / d > 0.9 ? d : 99;
    };
    let near = -1;
    let best = 98;
    snap.tools.forEach((t, i) => {
      const d = t.owner ? 99 : facing([t.p[0], t.p[1] + 0.08, t.p[2]], 2.6);
      if (d < best) [near, best] = [i, d];
    });
    const bell = this.assets.rooms.kerb.mark("bell").toArray();
    const atBell = facing(bell, 2.8) < 90;
    if (input.hit("KeyE") && loose) {
      if (near >= 0) {
        this.send.act({ a: "tool", i: near });
        this.sound.play("cloth", { volume: 0.9 });
      } else if (atBell) {
        this.sound.play("bell", { at: bell, volume: 1 });
        this.send.act({ a: "bell" });
        if (snap.bank < QUOTA) this.ui.toast(`Not yet: ${QUOTA - snap.bank} more winks`);
      }
    }
    if (input.hit("KeyQ") && mine && mine.tool >= 0) this.send.act({ a: "untool" });

    const lines: [string, string][] = [];
    let under = "";
    if (me.held) {
      if (prefs.hints && this.time - me.held.since < 6)
        lines.push(
          ["Wheel", "nearer or farther"],
          [keyFor("Mouse0"), prefs.carryToggle ? "to let go" : "let go to drop"],
        );
      const { kind } = this.start.memories[me.held.m];
      const others = snap.players.filter((p) => p.hold === me.held!.m && p.id !== this.net.id).length;
      if (
        (this.assets.things[kind].mass ?? 0) > 25 &&
        !others &&
        snap.players.length > 1 &&
        snap.memories[me.held.m].s > 0.8
      )
        under = "Too heavy for one";
    } else if (near >= 0) {
      const [name, what] = TOOL_NAMES[TOOL_KINDS[near]];
      lines.push([keyFor("KeyE"), name]);
      under = what;
    } else if (target) {
      const { kind, worth } = this.start.memories[target.m];
      const left = Math.max(1, Math.round(worth * snap.memories[target.m].c));
      lines.push(["", MEMORY_NAMES[kind][0]]);
      under = `${left} winks · ${MEMORY_NAMES[kind][1]}`;
    } else if (atBell)
      lines.push([
        keyFor("KeyE"),
        snap.bank >= QUOTA ? "Ring the bell and go home" : `The bell (${QUOTA - snap.bank} winks to go)`,
      ]);
    this.ui.prompt(lines, under, !!me.held);
    this.ui.gauge({
      bank: snap.bank,
      stir: snap.stir,
      clock: snap.clock,
      terror: snap.terror,
      time: this.time,
      breath: me.breath,
      aim: !!target || near >= 0 || !!me.held,
    });
    const tool = mine && mine.tool >= 0 ? snap.tools[mine.tool] : null;
    this.ui.tool(
      tool && mine ? TOOL_KINDS[mine.tool] : null,
      tool?.grudge ?? 0,
      tool?.full ?? false,
      prefs.hints
        ? [
            [keyFor("Mouse2"), "use"],
            [keyFor("KeyR"), "say sorry"],
            [keyFor("KeyQ"), "put down"],
          ]
        : [],
    );
    this.ui.wrongs(me.wrong, me.tiny);
  }

  private draw(s: Snapshot, dt: number): void {
    const { me, assets, time } = this;
    const camera = this.view.camera.position;
    const members = this.net.members;
    this.board.draw(s.bank, this.start.night, [...members.values()]);
    // Lamps gutter while the house moves, and in a night terror.
    const jitter =
      !prefs.steady && (this.shake > 0.3 || this.terror)
        ? Math.sin(time * 47) * Math.sin(time * 31) > 0.15
          ? 1
          : 0.35
        : 1;
    this.flicker += (jitter - this.flicker) * Math.min(1, dt * 25);
    const seen = this.seen();
    for (const [name, room] of Object.entries(assets.rooms)) {
      room.group.visible = seen.has(name);
      if (room.group.visible) room.setMood(name === "kerb" ? s.mood * 0.5 : s.mood, this.flicker);
    }
    this.sleeper(s, dt);
    this.dolls(dt);

    let lamp = 1;
    for (const id of [...this.movers.keys()]) {
      if (s.players.some((p) => p.id === id)) continue;
      this.group.remove(this.movers.get(id)!.root);
      this.movers.delete(id);
    }
    this.lodger.update(s.lodger, dt, time);
    this.light(this.lodger.lit, this.lodger.here.x, this.lodger.here.z);
    for (const p of s.players) {
      if (p.id === this.net.id) continue;
      let mover = this.movers.get(p.id);
      if (!mover) {
        const member = members.get(p.id) as Member | undefined;
        mover = new Mover(assets.cast, member?.face ?? 0, member?.name ?? "Somebody");
        this.movers.set(p.id, mover);
        this.group.add(mover.root);
      }
      mover.update(p, dt, time, this.lodger, camera);
      this.light(mover.lit, mover.root.position.x, mover.root.position.z);
      const from = mover.lampAt.getWorldPosition(new THREE.Vector3());
      const c = Math.cos(p.pitch);
      const to = from
        .clone()
        .add(new THREE.Vector3(-Math.sin(p.yaw) * c, Math.sin(p.pitch), -Math.cos(p.yaw) * c));
      this.lights.shine(lamp++, p.lamp && mover.root.visible ? 30 : 0, from, to);
      this.footsteps(p, mover);
    }
    for (; lamp < 4; lamp++) this.lights.shine(lamp, 0, camera, camera);

    s.memories.forEach((m, i) => {
      const memory = this.memories[i];
      memory.update(m, dt, time, assets.things[memory.kind].size[1]);
      this.light(memory.lit, memory.root.position.x, memory.root.position.z);
    });
    s.tools.forEach((t, i) => {
      const tool = this.tools[i];
      const owner = t.owner ? s.players.find((p) => p.id === t.owner) : undefined;
      tool.update(t, dt, time, !!owner?.using, !!owner?.sorry);
      if (t.owner === this.net.id) {
        if (tool.root.parent !== this.arms) this.arms.add(tool.root);
        const pat = owner?.sorry ? Math.sin(time * 7) * 0.012 : 0;
        tool.root.position.set(0.27 + this.sway.x, -0.27 + this.sway.y + pat, -0.5);
        tool.root.rotation.set(0.05, Math.PI + 0.06, 0);
        tool.root.scale.setScalar(0.72);
        this.light(tool.lit, me.p[0], me.p[2]);
      } else {
        const mover = t.owner ? this.movers.get(t.owner) : undefined;
        const parent = mover ? mover.hand : this.group;
        if (tool.root.parent !== parent) parent.add(tool.root);
        tool.root.scale.setScalar(1);
        if (mover) {
          tool.root.position.set(0, 0, 0);
          tool.root.rotation.set(-(owner?.pitch ?? 0), 0, 0);
          this.light(tool.lit, mover.root.position.x, mover.root.position.z);
        } else {
          tool.root.position.set(t.p[0], t.p[1] + 0.06, t.p[2]);
          tool.root.rotation.set(0, t.yaw + Math.PI, 0);
          this.light(tool.lit, t.p[0], t.p[2]);
        }
      }
    });
    for (const parcel of this.parcels) {
      this.light(parcel.lit, 0, PITCH);
      if (parcel.update(time)) {
        const at = parcel.root.position.toArray();
        this.sound.play("thud", { at, volume: 1, reach: 4 });
        this.particles.burst(at, {
          count: 30,
          color: 0x9a8a78,
          speed: 2,
          life: 1.2,
          size: 0.18,
          spread: 0.4,
        });
      }
    }
    const reaching = !!me.held;
    this.hands.forEach((h, i) => {
      const m = i ? 1 : -1;
      const armed = i === 1 && s.tools.some((t) => t.owner === this.net.id);
      const want =
        reaching || (i === 0 && !!s.players.find((p) => p.id === this.net.id)?.sorry) ? 1 : armed ? 0.55 : 0;
      h.out += (want - h.out) * (1 - Math.exp(-dt * 13));
      const wave = Math.sin(time * 2 + i) * 0.004;
      h.root.position.set(
        m * (0.36 - h.out * 0.07) + this.sway.x,
        -0.66 + h.out * 0.36 + this.sway.y + wave,
        -0.42 - h.out * 0.2,
      );
      h.root.rotation.set(1.95 + h.out * 0.25, m * 0.35, m * 0.2);
      h.root.visible = h.out > 0.02;
      this.light(this.handLit[i], me.p[0], me.p[2]);
    });
  }

  /** His face: lids that lift as he stirs, eyes that find you, breath under the quilt. */
  private sleeper(s: Snapshot, dt: number): void {
    const { rooms } = this.assets;
    const { moving, group } = rooms.sleeper;
    const breath = Math.sin(this.time * 1.55);
    shared.breath.value = breath * (this.terror ? 2.4 : 1 + s.stir / 90);
    const open = this.terror
      ? 1
      : THREE.MathUtils.smoothstep(s.stir, 45, 95) * (Math.sin(this.time * 0.9) > -0.4 ? 1 : 0.2);
    for (const side of ["l", "r"]) {
      const lid = moving.get(`lid_${side}`)!;
      lid.userData.home ??= lid.position.clone();
      lid.userData.open = THREE.MathUtils.lerp(lid.userData.open ?? 0, open, Math.min(1, dt * 6));
      const up = lid.userData.open as number;
      lid.position.copy(lid.userData.home).add(new THREE.Vector3(0, 0.17 * up, -0.2 * up));
      const eye = moving.get(`eye_${side}`)!;
      eye.userData.home ??= eye.quaternion.clone();
      const to = eye.worldToLocal(new THREE.Vector3(...this.me.eye)).normalize();
      eye.quaternion
        .copy(eye.userData.home)
        .multiply(
          new THREE.Quaternion().setFromEuler(
            new THREE.Euler(
              THREE.MathUtils.clamp(-to.y * 0.5, -0.5, 0.5),
              THREE.MathUtils.clamp(to.x * 0.6, -0.6, 0.6),
              0,
            ),
          ),
        );
    }
    const hour = 11 + s.clock * 8;
    this.hourHand.rotation.z = (-hour / 12) * Math.PI * 2;
    this.minuteHand.rotation.z = -(hour % 1) * Math.PI * 2;
    this.snoreAt -= dt * (1 + s.stir / 120);
    if (this.snoreAt < 0 && !this.terror) {
      this.snoreAt = 5.1;
      const at = group.localToWorld(new THREE.Vector3(0, 2.4, -2.6)).toArray();
      this.sound.play("snore", {
        at,
        volume: 0.8 - s.stir / 260,
        reach: 6,
        rate: 1 + s.stir / 400,
        spread: 0.03,
      });
      if (s.stir < 45)
        for (let i = 0; i < 3; i++)
          this.particles.burst([at[0], at[1] + 0.9 + i * 0.3, at[2] + 0.4], {
            count: 1,
            color: 0xc8d8ff,
            speed: 0.2,
            life: 3,
            size: 0.16 + i * 0.05,
            bright: 0.9,
            up: 0.5,
          });
    }
  }

  /** Pupils and audiences turn to look at you, but only while you are not looking at them. */
  private dolls(dt: number): void {
    const camera = this.view.camera;
    const out = new THREE.Vector3();
    for (const name of ["classroom", "stage", "bathroom", "dentist"] as const) {
      const room = this.assets.rooms[name];
      if (!room.group.visible) continue;
      for (const [key, node] of room.moving) {
        if (key === "duck") {
          const t = this.time * 0.13;
          node.position.x = Math.sin(t) * 2.6 - 1.2;
          node.position.z = Math.cos(t * 1.3) * 2.2 + 1.6;
          node.position.y = 0.2 + Math.sin(this.time * 1.7) * 0.03;
          node.rotation.y = t * 1.7;
          node.rotation.z = Math.sin(this.time * 1.3) * 0.05;
        } else if (key === "uvula") {
          node.rotation.z = Math.sin(this.time * 1.1) * 0.12;
          node.rotation.x = Math.sin(this.time * 0.8) * 0.08;
        } else {
          node.getWorldPosition(out);
          const seen = out.clone().project(camera);
          if (seen.z < 1 && Math.abs(seen.x) < 1.05 && Math.abs(seen.y) < 1.1) continue;
          const local = room.group.worldToLocal(new THREE.Vector3(...this.me.p)).sub(node.position);
          const want = Math.atan2(local.x, local.z);
          node.userData.face ??= key.startsWith("person")
            ? Math.atan2(-node.position.x, -node.position.z)
            : Math.PI;
          const turn = want - node.userData.face;
          node.rotation.y +=
            Math.atan2(Math.sin(turn - node.rotation.y), Math.cos(turn - node.rotation.y)) *
            Math.min(1, dt * 2.5);
        }
      }
    }
  }

  /** Rooms worth drawing: this one, and any reached through doorways in view. */
  private seen(): Set<string> {
    const { layout } = this.me;
    const camera = this.view.camera;
    camera.updateMatrixWorld();
    const frustum = new THREE.Frustum().setFromProjectionMatrix(
      new THREE.Matrix4().multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse),
    );
    const first = roomAt(layout, camera.position.x, camera.position.z) ?? layout[1];
    const out = new Set<string>([first.room]);
    const queue = [first];
    const door = new THREE.Sphere(new THREE.Vector3(), 1.95);
    while (queue.length) {
      const at = queue.pop()!;
      for (const [dx, dz] of [
        [1, 0],
        [-1, 0],
        [0, 1],
        [0, -1],
      ]) {
        const next = layout.find((p) => p.x === at.x + dx && p.z === at.z + dz);
        if (!next || out.has(next.room)) continue;
        // From the street the side rooms would show past the corners of the house.
        if (first.room === "kerb" && next.x !== first.x) continue;
        if ((at.room === "kerb" || next.room === "kerb") && at.room !== "sleeper" && next.room !== "sleeper")
          continue;
        door.center.set((at.x + dx / 2) * PITCH, 1.5, (at.z + dz / 2) * PITCH);
        if (!frustum.intersectsSphere(door)) continue;
        out.add(next.room);
        queue.push(next);
      }
    }
    return out;
  }

  private footsteps(p: PlayerView, mover: Mover): void {
    const before = this.steps.get(p.id) ?? 0;
    if (mover.steps === before) return;
    this.steps.set(p.id, mover.steps);
    this.step(
      p.p,
      p.crouch ? 0.12 : p.pace === 2 ? 0.7 : 0.38,
      p.wrong.includes("squeaky") && !p.crouch,
      false,
    );
  }

  private step(at: V3, volume: number, honk: boolean, mine: boolean): void {
    const room = roomAt(this.me.layout, at[0], at[2])?.room ?? "kerb";
    const wet = room === "bathroom" && at[1] < 0.3;
    const name = wet
      ? "step_wet"
      : room === "dentist"
        ? "step_gum"
        : room === "stage"
          ? "step_soft"
          : room === "kitchen"
            ? "step_soft"
            : "step_wood";
    this.sound.play(name, { at: mine ? undefined : at, volume: volume * (mine ? 0.55 : 1) });
    if (honk) this.sound.play("honk", { at: mine ? undefined : at, volume: 0.55 });
    if (wet) this.ripples(at, 0.09);
  }

  private ripples(at: V3, size: number): void {
    const room = this.assets.rooms.bathroom;
    if (!room.water || this.time - this.rippleAt < 0.09) return;
    this.rippleAt = this.time;
    const p = room.group.worldToLocal(new THREE.Vector3(...at));
    (room.water.uniforms.uRipples.value as THREE.Vector4[])[this.ripple++ % 8].set(p.x, p.z, this.time, size);
  }

  /** The camera: where the eyes are, and everything that disturbs them. */
  private look(dt: number): void {
    const { me, view } = this;
    const { camera, finish } = view;
    const ease = (rate: number) => 1 - Math.exp(-dt * rate);
    this.shake = Math.max(0, this.shake - dt * 0.75);
    this.hurt = Math.max(0, this.hurt - dt * 0.7);
    this.shut = Math.max(0, this.shut - dt);
    const mood = this.snap?.mood ?? 0;
    const eye = new THREE.Vector3(...me.eye);

    if (me.pace && !me.air && me.state === "ok") {
      this.stride += dt * (me.pace === 2 ? 13.5 : me.crouch ? 6 : 9);
      if (this.stride > Math.PI) {
        this.stride -= Math.PI;
        this.step(
          me.p,
          me.crouch ? 0.15 : me.pace === 2 ? 0.8 : 0.45,
          me.wrong.includes("squeaky") && !me.crouch,
          true,
        );
      }
      this.bob += ((prefs.bob ? 1 : 0) - this.bob) * ease(8);
    } else this.bob += (0 - this.bob) * ease(8);
    if (me.landed) {
      this.step(me.p, 0.9, false, true);
      this.sway.y -= Math.min(0.09, me.landed * 0.012);
      if (me.wet) {
        this.sound.play("splash", { volume: 0.7 });
        this.ripples(me.p, 0.25);
      }
    }
    eye.y += Math.sin(this.stride * 2) * 0.016 * this.bob * me.scale;
    this.sway.x +=
      (-this.input.dx * 0.0006 + Math.sin(this.stride) * 0.006 * this.bob - this.sway.x) * ease(9);
    this.sway.y +=
      (this.input.dy * 0.0005 - Math.abs(Math.cos(this.stride)) * 0.007 * this.bob - this.sway.y) * ease(9);

    this.roll += ((me.flipped ? Math.PI : 0) - this.roll) * ease(5);
    camera.position.copy(eye);
    camera.rotation.set(me.pitch, me.yaw, this.roll + Math.sin(this.stride) * 0.003 * this.bob, "YXZ");
    let fov = prefs.fov + (me.pace === 2 ? 4 : 0) + (me.tiny ? 4 : 0);
    const mine = this.snap?.players.find((p) => p.id === this.net.id);
    if (me.state === "caught" || me.state === "swallowed") {
      if (me.state === "caught") {
        // Held up to the shade, looking into it.
        const grip = new THREE.Vector3();
        this.lodger.grip(grip);
        const face = this.lodger.face;
        camera.position.lerp(grip.setY(grip.y + 1.38).lerp(face, -0.12), 0.94);
        camera.lookAt(face.setY(face.y - 0.1));
        camera.rotateZ(Math.sin(this.time * 13) * 0.05 * prefs.motion);
        fov = 52;
        this.shake = Math.max(this.shake, 0.3);
        this.hurt = Math.max(this.hurt, 0.5);
        me.yaw = Math.atan2(me.p[0] - this.lodger.here.x, me.p[2] - this.lodger.here.z);
      } else {
        const by = this.snap?.tools[1].owner;
        const at = by && this.snap?.players.find((p) => p.id === by);
        if (at) {
          me.p = [at.p[0], at.p[1], at.p[2]];
          camera.position.set(at.p[0], at.p[1] + 0.7, at.p[2]);
        }
        this.shake = Math.max(this.shake, 0.25);
      }
    }
    const k = this.shake * this.shake * 0.055 * prefs.motion;
    camera.position.x += Math.sin(this.time * 61) * k;
    camera.position.y += Math.sin(this.time * 53) * k;
    camera.rotation.z += Math.sin(this.time * 47) * k * 0.6;
    camera.fov += (fov - camera.fov) * ease(8);
    camera.updateProjectionMatrix();
    camera.updateMatrixWorld();

    // His sleep bends the far end of things.
    const wild = (mood * mood * (this.terror ? 1.5 : 1) + (this.shake > 0.5 ? 0.5 : 0)) * prefs.motion;
    shared.bend.value.set(
      Math.sin(this.time * 0.53) * 0.007 * wild,
      Math.sin(this.time * 0.37 + 1) * 0.006 * wild,
    );
    const lids = this.shut > 0 || this.time < this.boxedUntil - 0.2 ? 1 : me.state === "swallowed" ? 0.62 : 0;
    this.lids += (lids - this.lids) * ease(lids > this.lids ? 40 : 6);
    finish.set("lids", this.lids < 0.01 ? 0 : this.lids);
    finish.set("mood", mood);
    finish.set("hurt", this.hurt);
    view.aberration.offset.setScalar(
      0.0005 + (0.0022 * mood + this.hurt * 0.003 + this.shake * 0.002) * prefs.motion,
    );

    const c = me.aim;
    const lampAt = camera.localToWorld(new THREE.Vector3(-0.1, 0.16, 0.05));
    const hit = me.point(8).far;
    // Close walls would burn out in one's own lamp.
    const near = Math.min(1, Math.max(0.16, (hit / 3.4) ** 1.1));
    const lit = me.lamp && (me.state === "ok" || me.state === "floating") ? 34 * near * this.flicker : 0;
    if (me.state === "caught")
      this.lights.shine(0, 5, lampAt, this.lodger.face); // by his own light you see his teeth
    else
      this.lights.shine(
        0,
        lit,
        lampAt,
        eye.clone().add(new THREE.Vector3(c[0], c[1], c[2]).multiplyScalar(6)),
      );
    if (mine)
      me.load =
        mine.hold >= 0
          ? ((this.assets.things[this.start.memories[mine.hold].kind].mass ?? 0) *
              this.snap!.memories[mine.hold].s ** 1.8) /
            Math.max(1, this.snap!.players.filter((p) => p.hold === mine.hold).length)
          : 0;
    this.sound.listen(camera.position.toArray(), me.yaw, me.flipped);
  }

  private hear(dt: number): void {
    const { sound, snap, loops } = this;
    if (!snap) return;
    const at = this.lodger.here.toArray();
    const here = snap.lodger.mode !== "away";
    loops.lamp ??= sound.loop("loop_lamp", { at, volume: 0, reach: 2.6 });
    loops.night ??= sound.loop("loop_night", { volume: 0 });
    loops.water ??= sound.loop("loop_water", { at, volume: 0, reach: 4 });
    loops.vacuum ??= sound.loop("loop_vacuum", { at, volume: 0, reach: 3 });
    loops.heart ??= sound.loop("loop_heart", { volume: 0 });
    loops.lamp?.move([at[0], 2.6, at[2]]);
    loops.lamp?.volume(here ? 0.8 : 0);
    loops.night?.volume(this.here === "kerb" ? 0.5 : 0, 0.5);
    const bath = this.assets.rooms.bathroom.group.position;
    loops.water?.move([bath.x, 0.5, bath.z]);
    loops.water?.volume(0.6);
    const sucking = snap.players.find((p) => p.using && p.tool === 1);
    if (sucking) loops.vacuum?.move(sucking.id === this.net.id ? this.muzzle() : this.placeOf(sucking.id));
    loops.vacuum?.volume(sucking && !snap.tools[1].full ? 0.7 : 0);
    const far = here ? this.near(at) : 99;
    const hunted = snap.lodger.mode === "hunt" || snap.lodger.mode === "grab";
    loops.heart?.volume(
      far < 14 && this.here !== "kerb" ? Math.min(0.9, (1 - far / 14) * (hunted ? 1.5 : 0.8)) : 0,
    );
    if (this.lodger.steps !== this.lodgerSteps) {
      this.lodgerSteps = this.lodger.steps;
      sound.play("lodger_step", {
        at,
        volume: 0.9 * (snap.lodger.s < 1 ? 0.3 : 1),
        reach: 3.5,
        rate: snap.lodger.s < 1 ? 1.8 : 1,
      });
      if (far < 5) this.shake = Math.max(this.shake, 0.16);
    }
    this.tickAt -= dt;
    if (this.tickAt < 0) {
      this.tickAt = snap.clock > 0.9 ? 0.5 : 1;
      snap.memories.forEach((m, i) => {
        if (this.memories[i].kind === "clock" && m.where === 0)
          sound.play("tick", { at: m.p, volume: 0.5, spread: 0.02 });
      });
      if (this.here === "sleeper")
        sound.play("tick", {
          at: this.assets.rooms.sleeper.mark("clock").toArray(),
          volume: 0.6,
          rate: 0.8,
          spread: 0.02,
        });
    }
    const chase = hunted && far < 18 && this.here !== "kerb";
    const tense = Math.min(1, snap.mood * 1.5);
    sound.score(
      this.over
        ? {}
        : {
            calm: chase ? 0.15 : 0.55,
            tense: chase ? 0.2 : tense * 0.6,
            hunt: chase || this.terror ? 0.75 : 0,
          },
    );
  }

  stop(): void {
    for (const loop of Object.values(this.loops)) loop?.stop();
    for (const undo of this.disposables) undo();
    this.arms.removeFromParent();
    for (const room of Object.values(this.assets.rooms)) room.group.visible = true;
    const { finish } = this.view;
    for (const name of ["lids", "hurt", "mood"] as const) finish.set(name, 0);
    shared.bend.value.set(0, 0);
    this.lights.dispose();
    this.lodger.light.dispose();
    this.board.dispose();
    for (const m of this.movers.values()) m.tag.material.map?.dispose();
    for (const { lit } of [...this.memories, ...this.tools]) lit.dispose();
    for (const lit of this.handLit) lit.dispose();
    this.sound.heard = null;
    this.ui.black(null);
    this.ui.hideHud();
    this.me.free();
    this.view.scene.clear();
  }

  get debug(): object {
    return {
      snap: this.snap,
      p: this.me.p,
      held: this.me.held,
      here: this.here,
      state: this.me.state,
      info: this.view.renderer.info.render,
      time: this.time,
    };
  }
}

/** Keeps things that sit inside the lamp's beam from burning white. */
const SOFT = {
  fragment:
    "outgoingLight = outgoingLight / (1.0 + 5.0 * max(outgoingLight.r, max(outgoingLight.g, outgoingLight.b)));",
};

/** Dust hanging in the air round the viewer, wherever they go. */
function motes(): THREE.Points {
  const count = 420;
  const at = new Float32Array(count * 3).map(() => Math.random() * 12);
  const geometry = new THREE.BufferGeometry().setAttribute("position", new THREE.BufferAttribute(at, 3));
  const material = new THREE.ShaderMaterial({
    transparent: true,
    depthWrite: false,
    blending: THREE.AdditiveBlending,
    uniforms: { uTime: shared.time },
    vertexShader: /* glsl */ `
      uniform float uTime; varying float vA;
      void main() {
        vec3 drift = vec3(sin(uTime * 0.11 + position.y), uTime * -0.04 + sin(uTime * 0.3 + position.x) * 0.1, cos(uTime * 0.13 + position.x));
        vec3 p = mod(position + drift - cameraPosition, 12.0) - 6.0;
        vec4 mv = viewMatrix * vec4(p + cameraPosition, 1.0);
        vA = smoothstep(6.0, 2.5, length(p)) * smoothstep(0.25, 0.9, -mv.z);
        gl_Position = projectionMatrix * mv; gl_PointSize = clamp(9.0 / max(0.4, -mv.z), 1.0, 7.0);
      }`,
    fragmentShader:
      "varying float vA; void main() { float d = length(gl_PointCoord - 0.5); gl_FragColor = vec4(vec3(1.0, 0.92, 0.78) * smoothstep(0.5, 0.1, d) * vA * 0.055, 1.0); }",
  });
  const points = new THREE.Points(geometry, material);
  points.frustumCulled = false;
  return points;
}
