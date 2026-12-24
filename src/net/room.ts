import {
  type Act,
  type GameEvent,
  MAX_PLAYERS,
  type Report,
  type Snapshot,
  type Start,
} from "../sim/types.ts";
import type { Transport } from "./transport.ts";

export interface Member {
  id: string;
  name: string;
  /** Which of the four faces, and so which colour of overalls. */
  face: number;
}

export type ToHost =
  | { t: "hi"; name: string; face: number }
  | { t: "face"; face: number }
  | { t: "s"; r: Report }
  | { t: "act"; act: Act }
  | { t: "ping" };
export type ToGuest =
  | { t: "roster"; list: Member[]; night: number; playing: boolean }
  | { t: "start"; start: Start }
  | { t: "snap"; s: Snapshot }
  | { t: "ev"; list: GameEvent[] }
  | { t: "no"; why: string }
  | { t: "ping" };

const LETTERS = "ABCDEFGHJKLMNPQRSTUVWXYZ";
const SILENCE = 9000; // a closed laptop never says goodbye
const newCode = () =>
  [...crypto.getRandomValues(new Uint8Array(5))].map((b) => LETTERS[b % LETTERS.length]).join("");
const number = (v: unknown): v is number => typeof v === "number" && Number.isFinite(v);
const triple = (v: unknown): boolean => Array.isArray(v) && v.length === 3 && v.every(number);

/** Guests are strangers' browsers: only let well-formed messages near the rules. */
function sound(r: Report): boolean {
  return (
    !!r &&
    number(r.v) &&
    triple(r.p) &&
    number(r.yaw) &&
    number(r.pitch) &&
    number(r.pace) &&
    (r.hold === null || triple(r.hold))
  );
}
function soundAct(act: Act): boolean {
  if (!act) return false;
  if (act.a === "grab") return Number.isInteger(act.m) && triple(act.at);
  if (act.a === "tool") return Number.isInteger(act.i);
  if (act.a === "wave") return Number.isInteger(act.n);
  return act.a === "drop" || act.a === "untool" || act.a === "bell";
}

/** The people in one room, and the pipes between them. The host is the hub. */
export class Room {
  readonly members = new Map<string, Member>();
  code = "";
  isHost = false;
  night = 1;
  playing = false;
  onroster: () => void = () => {};
  onjoin: (id: string) => void = () => {};
  onleave: (id: string) => void = () => {};
  onreport: (id: string, r: Report) => void = () => {};
  onact: (id: string, act: Act) => void = () => {};
  onguest: (m: ToGuest) => void = () => {};
  onlost: (why: string) => void = () => {};
  private hub = "";
  private readonly heard = new Map<string, number>();
  private closed = false;
  private readonly pulse: ReturnType<typeof setInterval>;
  private readonly wire: Transport;

  constructor(wire: Transport) {
    this.wire = wire;
    wire.onmessage = (peer, m) =>
      this.isHost ? this.fromGuest(peer, m as ToHost) : this.fromHost(m as ToGuest);
    wire.ongone = (peer) => (this.isHost ? this.lose(peer) : this.fail("The host has left."));
    wire.onerror = (why) => !this.isHost && this.members.size === 0 && this.fail(why);
    this.pulse = setInterval(() => this.beat(), 1500);
  }

  get id(): string {
    return this.wire.id;
  }

  async host(name: string, face: number): Promise<void> {
    this.isHost = true;
    this.code = newCode();
    await this.wire.open(this.code);
    this.members.set(this.id, { id: this.id, name, face });
  }

  async join(code: string, name: string, face: number): Promise<void> {
    this.code = code;
    await this.wire.open(null);
    this.hub = await this.wire.connect(code);
    this.heard.set(this.hub, Date.now());
    this.tell({ t: "hi", name, face });
  }

  /** Guest to host. */
  tell(m: ToHost, fast = false): void {
    this.wire.send(this.hub, m, fast);
  }

  /** Host to every guest. */
  all(m: ToGuest, fast = false): void {
    for (const id of this.members.keys()) if (id !== this.id) this.wire.send(id, m, fast);
  }

  one(id: string, m: ToGuest): void {
    this.wire.send(id, m, false);
  }

  setFace(face: number): void {
    if (!this.isHost) this.tell({ t: "face", face });
    else this.reface(this.id, face);
  }

  share(): void {
    this.all({ t: "roster", list: [...this.members.values()], night: this.night, playing: this.playing });
    this.onroster();
  }

  private reface(id: string, face: number): void {
    const me = this.members.get(id);
    if (
      !me ||
      !(face >= 0 && face < 4) ||
      [...this.members.values()].some((m) => m !== me && m.face === face)
    )
      return;
    me.face = face;
    this.share();
  }

  private fromGuest(id: string, m: ToHost): void {
    this.heard.set(id, Date.now());
    if (m?.t === "hi" && !this.members.has(id)) {
      if (this.members.size >= MAX_PLAYERS) {
        this.one(id, { t: "no", why: "That van is full." });
        return;
      }
      const taken = new Set([...this.members.values()].map((q) => q.face));
      const face =
        Number.isInteger(m.face) && m.face >= 0 && m.face < 4 && !taken.has(m.face)
          ? m.face
          : [0, 1, 2, 3].find((f) => !taken.has(f))!;
      this.members.set(id, { id, name: String(m.name ?? "").slice(0, 16) || "Somebody", face });
      this.share();
      this.onjoin(id);
      return;
    }
    if (!this.members.has(id)) return;
    if (m.t === "s" && sound(m.r)) this.onreport(id, m.r);
    else if (m.t === "act" && soundAct(m.act)) this.onact(id, m.act);
    else if (m.t === "face") this.reface(id, m.face);
  }

  private fromHost(m: ToGuest): void {
    this.heard.set(this.hub, Date.now());
    if (m.t === "no") this.fail(m.why);
    else if (m.t === "roster") {
      this.members.clear();
      for (const q of m.list) this.members.set(q.id, q);
      this.night = m.night;
      this.playing = m.playing;
      this.onroster();
    } else this.onguest(m);
  }

  private lose(id: string): void {
    if (!this.members.delete(id)) return;
    this.wire.drop(id);
    this.share();
    this.onleave(id);
  }

  private beat(): void {
    const now = Date.now();
    if (this.isHost) {
      this.all({ t: "ping" });
      for (const id of [...this.members.keys()])
        if (id !== this.id && now - (this.heard.get(id) ?? now) > SILENCE) this.lose(id);
    } else if (this.hub) {
      this.tell({ t: "ping" });
      if (now - (this.heard.get(this.hub) ?? now) > SILENCE) this.fail("Lost contact with the host.");
    }
  }

  private fail(why: string): void {
    if (this.closed) return;
    this.leave();
    this.onlost(why);
  }

  leave(): void {
    this.closed = true;
    clearInterval(this.pulse);
    this.wire.close();
  }
}
