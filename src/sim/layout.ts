import type { Placement, RoomName, V3 } from "./types.ts";

export const PITCH = 16;
const CELLS: [number, number][] = [
  [-1, 0],
  [1, 0],
  [-1, -1],
  [0, -1],
  [1, -1],
];
export const WANDERERS: RoomName[] = ["kitchen", "classroom", "bathroom", "stage", "dentist"];

/** A small seeded generator, so a night can be replayed. */
export class Rng {
  private s: number;
  constructor(seed: number) {
    this.s = seed >>> 0;
  }
  next(): number {
    this.s = (this.s + 0x6d2b79f5) >>> 0;
    let t = this.s;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  }
  range(a: number, b: number): number {
    return a + (b - a) * this.next();
  }
  int(n: number): number {
    return Math.floor(this.next() * n);
  }
  pick<T>(list: readonly T[]): T {
    return list[this.int(list.length)];
  }
  shuffle<T>(list: readonly T[]): T[] {
    const out = [...list];
    for (let i = out.length - 1; i > 0; i--) {
      const j = this.int(i + 1);
      [out[i], out[j]] = [out[j], out[i]];
    }
    return out;
  }
}

/** The sleeper in the middle, the van in front, and five rooms that will not stay put. */
export function makeLayout(rng: Rng): Placement[] {
  const rooms = rng.shuffle(WANDERERS);
  return [
    { room: "sleeper", x: 0, z: 0, turn: 0 },
    { room: "kerb", x: 0, z: 1, turn: 0 },
    ...CELLS.map(([x, z], i) => ({ room: rooms[i], x, z, turn: rng.int(4) })),
  ];
}

/** Two or three rooms trade cells. They never turn, so nobody inside feels a thing. */
export function shiftLayout(layout: Placement[], rng: Rng): Placement[] {
  const moving = rng
    .shuffle(layout.filter((p) => WANDERERS.includes(p.room)))
    .slice(0, rng.next() < 0.4 ? 3 : 2);
  return layout.map((p) => {
    const i = moving.indexOf(p);
    if (i < 0) return p;
    const to = moving[(i + 1) % moving.length];
    return { ...p, x: to.x, z: to.z };
  });
}

export const cellOf = (v: number): number => Math.round(v / PITCH);

export function roomAt(layout: Placement[], x: number, z: number): Placement | undefined {
  const [cx, cz] = [cellOf(x), cellOf(z)];
  return layout.find((p) => p.x === cx && p.z === cz);
}

/** Where a point goes when the room round it moves; doorways are pulled inside, they may be shut. */
export function carried(from: Placement[], to: Placement[], p: V3): V3 {
  const old = roomAt(from, p[0], p[2]);
  const now = old && to.find((q) => q.room === old.room);
  if (!old || !now || (old.x === now.x && old.z === now.z)) return p;
  const inside = (v: number) => Math.max(-6.4, Math.min(6.4, v));
  return [now.x * PITCH + inside(p[0] - old.x * PITCH), p[1], now.z * PITCH + inside(p[2] - old.z * PITCH)];
}

/** Room space to world space. */
export function placed(at: Placement, p: V3): V3 {
  const a = (at.turn * Math.PI) / 2;
  const [c, s] = [Math.cos(a), Math.sin(a)];
  return [at.x * PITCH + p[0] * c + p[2] * s, p[1], at.z * PITCH - p[0] * s + p[2] * c];
}

/** Doorways at the edge of the dream, where a shut door stands: position and facing. */
export function deadEnds(layout: Placement[]): { p: V3; yaw: number }[] {
  const out: { p: V3; yaw: number }[] = [];
  const taken = new Set(layout.map((p) => `${p.x},${p.z}`));
  for (const cell of layout) {
    if (cell.room === "kerb") continue;
    for (const [dx, dz] of [
      [1, 0],
      [-1, 0],
      [0, 1],
      [0, -1],
    ]) {
      const next = `${cell.x + dx},${cell.z + dz}`;
      // Beside the kerb there is a doorway only on the sleeper's side.
      if (taken.has(next) && !(next === "0,1" && cell.room !== "sleeper")) continue;
      out.push({
        p: [cell.x * PITCH + dx * 7.35, 0, cell.z * PITCH + dz * 7.35],
        yaw: Math.atan2(-dx, -dz),
      });
    }
  }
  return out;
}
