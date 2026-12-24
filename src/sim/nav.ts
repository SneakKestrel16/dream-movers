import { PITCH } from "./layout.ts";
import type { Placement, RoomName, RoomShape, V3 } from "./types.ts";

const STEP = 0.5;
const N = PITCH / STEP; // squares along a room
const [X0, Z0] = [-1.5 * PITCH, -1.5 * PITCH];
const [W, H] = [3 * N, 2 * N];

/** Floor plan for the Lodger: which half-metre squares he can stand on. He never goes outside. */
export class Nav {
  private readonly plans = new Map<RoomName, Uint8Array>();
  private free = new Uint8Array(W * H);

  constructor(shapes: Record<RoomName, RoomShape>) {
    for (const [name, shape] of Object.entries(shapes) as [RoomName, RoomShape][])
      this.plans.set(name, plan(shape));
  }

  arrange(layout: Placement[]): void {
    this.free = new Uint8Array(W * H);
    const taken = new Set(layout.map((p) => `${p.x},${p.z}`));
    for (const at of layout) {
      if (at.room === "kerb") continue;
      const from = this.plans.get(at.room)!;
      for (let j = 0; j < N; j++)
        for (let i = 0; i < N; i++) {
          // Turn the square back into the room's own directions.
          let [a, b] = [i, j];
          for (let q = 0; q < at.turn; q++) [a, b] = [N - 1 - b, a];
          if (!from[b * N + a]) continue;
          const edge = i < 2 ? [-1, 0] : i >= N - 2 ? [1, 0] : j < 2 ? [0, -1] : j >= N - 2 ? [0, 1] : null;
          if (edge) {
            const next = `${at.x + edge[0]},${at.z + edge[1]}`;
            if (!taken.has(next) || next === "0,1") continue;
          }
          this.free[((at.z + 1) * N + j) * W + (at.x + 1) * N + i] = 1;
        }
    }
  }

  private at(x: number, z: number): number {
    const i = Math.floor((x - X0) / STEP);
    const j = Math.floor((z - Z0) / STEP);
    return i < 0 || j < 0 || i >= W || j >= H ? -1 : j * W + i;
  }

  open(x: number, z: number): boolean {
    const k = this.at(x, z);
    return k >= 0 && this.free[k] === 1;
  }

  /** The nearest open square, looking in widening rings. */
  nearest(x: number, z: number): number {
    const i0 = Math.floor((x - X0) / STEP);
    const j0 = Math.floor((z - Z0) / STEP);
    for (let r = 0; r < 14; r++)
      for (let dj = -r; dj <= r; dj++)
        for (let di = -r; di <= r; di++) {
          if (Math.max(Math.abs(di), Math.abs(dj)) !== r) continue;
          const [i, j] = [i0 + di, j0 + dj];
          if (i >= 0 && j >= 0 && i < W && j < H && this.free[j * W + i]) return j * W + i;
        }
    return -1;
  }

  point(k: number): V3 {
    return [X0 + ((k % W) + 0.5) * STEP, 0, Z0 + (Math.floor(k / W) + 0.5) * STEP];
  }

  /** A* over the squares, then corners cut wherever the straight line is clear. */
  path(from: V3, to: V3): V3[] {
    const [a, b] = [this.nearest(from[0], from[2]), this.nearest(to[0], to[2])];
    if (a < 0 || b < 0) return [];
    const cost = new Float32Array(W * H).fill(Number.POSITIVE_INFINITY);
    const back = new Int32Array(W * H).fill(-1);
    const guess = (k: number) => Math.hypot((k % W) - (b % W), Math.floor(k / W) - Math.floor(b / W));
    const heap: [number, number][] = [[guess(a), a]];
    cost[a] = 0;
    while (heap.length) {
      const [f, k] = pop(heap);
      if (k === b) break;
      if (f > cost[k] + guess(k) + 0.001) continue;
      const i = k % W;
      for (let dj = -1; dj <= 1; dj++)
        for (let di = -1; di <= 1; di++) {
          if (!(di || dj) || i + di < 0 || i + di >= W) continue;
          const n = k + dj * W + di;
          if (n < 0 || n >= W * H || !this.free[n]) continue;
          if (di && dj && (!this.free[k + di] || !this.free[k + dj * W])) continue;
          const c = cost[k] + Math.hypot(di, dj);
          if (c >= cost[n]) continue;
          cost[n] = c;
          back[n] = k;
          push(heap, [c + guess(n), n]);
        }
    }
    if (back[b] < 0 && a !== b) return [];
    const steps: V3[] = [];
    for (let k = b; k !== -1; k = back[k]) steps.push(this.point(k));
    steps.reverse();
    const out: V3[] = [];
    for (let i = 0; i < steps.length; ) {
      let j = steps.length - 1;
      while (j > i + 1 && !this.clear(steps[i], steps[j])) j--;
      if (j <= i) break;
      out.push(steps[j]);
      i = j;
    }
    return out;
  }

  clear(a: V3, b: V3): boolean {
    const n = Math.ceil(Math.hypot(b[0] - a[0], b[2] - a[2]) / 0.2);
    for (let i = 0; i <= n; i++)
      if (!this.open(a[0] + ((b[0] - a[0]) * i) / n, a[2] + ((b[2] - a[2]) * i) / n)) return false;
    return true;
  }
}

function push(heap: [number, number][], item: [number, number]): void {
  heap.push(item);
  for (let i = heap.length - 1; i > 0; ) {
    const p = (i - 1) >> 1;
    if (heap[p][0] <= heap[i][0]) break;
    [heap[p], heap[i]] = [heap[i], heap[p]];
    i = p;
  }
}

function pop(heap: [number, number][]): [number, number] {
  const top = heap[0];
  const last = heap.pop()!;
  if (heap.length) {
    heap[0] = last;
    for (let i = 0; ; ) {
      let c = 2 * i + 1;
      if (c >= heap.length) break;
      if (c + 1 < heap.length && heap[c + 1][0] < heap[c][0]) c++;
      if (heap[i][0] <= heap[c][0]) break;
      [heap[c], heap[i]] = [heap[i], heap[c]];
      i = c;
    }
  }
  return top;
}

/** Squares of one room that no waist-high thing covers, with room for his shoulders. */
function plan(shape: RoomShape): Uint8Array {
  const free = new Uint8Array(N * N);
  for (let j = 0; j < N; j++)
    for (let i = 0; i < N; i++) {
      const x = -PITCH / 2 + (i + 0.5) * STEP;
      const z = -PITCH / 2 + (j + 0.5) * STEP;
      const inner = Math.max(Math.abs(x), Math.abs(z)) < 6.6;
      const door = Math.min(Math.abs(x), Math.abs(z)) < 0.9;
      free[j * N + i] = inner || door ? 1 : 0;
    }
  for (const { t, p, q, d } of shape.solids) {
    // Reach of the shape along the world axes, from its rotation matrix.
    const [x, y, z, w] = q;
    const m = [
      [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
      [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
      [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
    ];
    let half = t === "b" ? d : t === "c" ? [d[0], d[1], d[0]] : [0, 0, 0];
    let mid = [0, 0, 0];
    if (t === "h") {
      const lo = [9, 9, 9];
      const hi = [-9, -9, -9];
      for (let i = 0; i < d.length; i++) {
        lo[i % 3] = Math.min(lo[i % 3], d[i]);
        hi[i % 3] = Math.max(hi[i % 3], d[i]);
      }
      half = [0, 1, 2].map((i) => (hi[i] - lo[i]) / 2);
      mid = [0, 1, 2].map((i) => (hi[i] + lo[i]) / 2);
    }
    const c = [0, 1, 2].map((r) => p[r] + m[r][0] * mid[0] + m[r][1] * mid[1] + m[r][2] * mid[2]);
    const reach = Math.abs(m[1][0]) * half[0] + Math.abs(m[1][1]) * half[1] + Math.abs(m[1][2]) * half[2];
    if (c[1] + reach < 0.5 || c[1] - reach > 2.2 || half[0] > 6) continue;
    const pad = 0.3;
    for (let j = 0; j < N; j++)
      for (let i = 0; i < N; i++) {
        const dx = -PITCH / 2 + (i + 0.5) * STEP - c[0];
        const dz = -PITCH / 2 + (j + 0.5) * STEP - c[2];
        // Into the shape's own frame, ignoring height: near enough for furniture that stands.
        const a = Math.abs(m[0][0] * dx + m[2][0] * dz);
        const b = Math.abs(m[0][2] * dx + m[2][2] * dz);
        if (a < half[0] + pad && b < half[2] + pad) free[j * N + i] = 0;
      }
  }
  return free;
}
