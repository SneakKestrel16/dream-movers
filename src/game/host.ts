import type { Room } from "../net/room.ts";
import type { Rapier } from "../sim/physics.ts";
import { DT, Sim } from "../sim/sim.ts";
import type {
  Act,
  GameEvent,
  Report,
  RoomName,
  RoomShape,
  Snapshot,
  Start,
  ThingShape,
} from "../sim/types.ts";

/** Runs the rules in the host's tab and tells everybody, the host's own screen included. */
export class Host {
  readonly sim: Sim;
  onsnap: (s: Snapshot) => void = () => {};
  onevents: (list: GameEvent[]) => void = () => {};
  private readonly timer: Worker;
  private last = performance.now();
  private owed = 0;
  private ticks = 0;
  private readonly room: Room;

  constructor(
    R: Rapier,
    rooms: Record<RoomName, RoomShape>,
    things: Record<string, ThingShape>,
    room: Room,
    seed: number,
  ) {
    this.room = room;
    this.sim = new Sim(R, rooms, things, seed, room.night, [...room.members.keys()]);
    room.onreport = (id, r) => this.sim.report(id, r);
    room.onact = (id, act) => this.sim.act(id, act);
    room.onjoin = (id) => {
      this.sim.join(id);
      room.one(id, { t: "start", start: this.sim.current() });
    };
    room.onleave = (id) => this.sim.leave(id);
    // Browsers put a hidden tab's timers to sleep, but not a worker's: alt-tabbing must not stop the night.
    const code = "setInterval(() => postMessage(0), 1000 / 60);";
    this.timer = new Worker(URL.createObjectURL(new Blob([code], { type: "text/javascript" })));
    this.timer.onmessage = () => this.tick();
  }

  get start(): Start {
    return this.sim.start;
  }

  report(r: Report): void {
    this.sim.report(this.room.id, r);
  }

  act(act: Act): void {
    this.sim.act(this.room.id, act);
  }

  private tick(): void {
    const now = performance.now();
    this.owed = Math.min(0.25, this.owed + (now - this.last) / 1000);
    this.last = now;
    let stepped = false;
    while (this.owed >= DT) {
      this.owed -= DT;
      this.sim.step();
      this.ticks++;
      stepped = true;
    }
    if (!stepped) return;
    const events = this.sim.drain();
    if (events.length) {
      this.room.all({ t: "ev", list: events });
      this.onevents(events);
    }
    const s = this.sim.snapshot();
    if (this.ticks % 2 === 0) this.room.all({ t: "snap", s }, true);
    this.onsnap(s);
  }

  stop(): void {
    this.timer.terminate();
    this.room.onreport = this.room.onact = this.room.onjoin = this.room.onleave = () => {};
    this.sim.free();
  }
}
