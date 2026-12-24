/** What host and guests say to each other, and the numbers both need to agree on. */
export type V3 = [number, number, number];

export interface Solid {
  t: "b" | "c" | "h";
  p: V3;
  q: [number, number, number, number];
  d: number[];
}

export interface RoomShape {
  height: number;
  solids: Solid[];
  spawns: { at: V3; size: Size }[];
  marks: Record<string, V3>;
}

export type Size = "small" | "medium" | "large";
export interface ThingShape {
  size: V3;
  solids: Solid[];
  size_class?: Size;
  mass?: number;
  value?: number;
  fragile?: number;
}

export const ROOM_NAMES = [
  "sleeper",
  "kitchen",
  "classroom",
  "bathroom",
  "stage",
  "dentist",
  "kerb",
] as const;
export type RoomName = (typeof ROOM_NAMES)[number];

export const MEMORY_KINDS = [
  "photo",
  "trophy",
  "goldfish",
  "globe",
  "phone",
  "cake",
  "jack",
  "postbox",
  "clock",
  "piano",
  "horse",
] as const;
export type MemoryKind = (typeof MEMORY_KINDS)[number];

export const TOOL_KINDS = ["belittler", "gulp", "upsy"] as const;
export type ToolKind = (typeof TOOL_KINDS)[number];

export const HANDICAPS = ["tiny", "flipped", "swapped", "squeaky"] as const;
export type Handicap = (typeof HANDICAPS)[number];

export const QUOTA = 40; // winks: nobody can do without forty of them
export const NIGHT = 600; // seconds from eleven to seven
export const MAX_PLAYERS = 4;
export const SIZE = { radius: 0.24, height: 1.12, eye: 0.98, crouch: 0.55 };
export const TINY = 0.45;

/** What a player tells the host, many times a second. */
export interface Report {
  /** Which house the position belongs to: rooms move, so an old one would be in the wrong place. */
  v: number;
  p: V3;
  yaw: number;
  pitch: number;
  /** 0 still, 1 walking, 2 running */
  pace: number;
  crouch: boolean;
  air: boolean;
  lamp: boolean;
  hold: V3 | null;
  use: boolean;
  sorry: boolean;
}

export type Act =
  | { a: "grab"; m: number; at: V3 }
  | { a: "drop" }
  | { a: "tool"; i: number }
  | { a: "untool" }
  | { a: "bell" }
  | { a: "wave"; n: number };

export type PlayerState = "ok" | "caught" | "boxed" | "swallowed" | "floating";

export interface PlayerView {
  id: string;
  p: V3;
  yaw: number;
  pitch: number;
  pace: number;
  crouch: boolean;
  air: boolean;
  lamp: boolean;
  state: PlayerState;
  tool: number;
  hold: number;
  tiny: boolean;
  wrong: Handicap[];
  using: boolean;
  sorry: boolean;
}

export interface MemoryView {
  i: number;
  p: V3;
  q: [number, number, number, number];
  s: number;
  /** 0..1, how much of it is left */
  c: number;
  balloons: number;
  /** 0 in the house, 1 packed in the van, 2 inside Gulp, 3 in the Lodger's arms */
  where: 0 | 1 | 2 | 3;
}

export interface ToolView {
  p: V3;
  yaw: number;
  owner: string | null;
  grudge: number;
  full: boolean;
}

export type LodgerMode = "away" | "roam" | "listen" | "hunt" | "grab" | "stunned" | "carry";
export interface LodgerView {
  p: V3;
  yaw: number;
  mode: LodgerMode;
  speed: number;
  s: number;
  float: number;
  victim: string | null;
}

export interface Snapshot {
  t: number;
  v: number;
  clock: number;
  stir: number;
  mood: number;
  terror: boolean;
  bank: number;
  players: PlayerView[];
  memories: MemoryView[];
  tools: ToolView[];
  lodger: LodgerView;
}

export interface Placement {
  room: RoomName;
  x: number;
  z: number;
  /** quarter turns */
  turn: number;
}

export type GameEvent =
  | { e: "shift"; v: number; layout: Placement[] }
  | { e: "warn" }
  | { e: "bump"; m: number; p: V3; hard: number; lost: number }
  | { e: "packed"; m: number; worth: number; bank: number; by: string[] }
  | { e: "zap"; tool: number; who: string; to: V3; hit: boolean }
  | {
      e: "backfire";
      tool: number;
      who: string;
      victim: string;
      what: "tiny" | "float" | "swallow" | "launch" | "grow";
    }
  | { e: "spit"; who: string; p: V3 }
  | { e: "gulped"; who: string; m: number }
  | { e: "push"; who: string; v: V3 }
  | { e: "float"; who: string; time: number }
  | { e: "pop"; p: V3 }
  | { e: "seen"; who: string }
  | { e: "caught"; who: string }
  | { e: "rescued"; who: string }
  | { e: "boxed"; who: string; wrong: Handicap | null; parcel: number }
  | { e: "unboxed"; who: string }
  | { e: "lodger"; what: "wake" | "hear" | "tidy" | "stun" }
  | { e: "terror"; on: boolean }
  | { e: "quota" }
  | { e: "wave"; who: string; n: number }
  | { e: "end"; result: Result };

export interface Tally {
  packed: number;
  broken: number;
  caught: number;
  backfired: number;
  sorry: number;
  steps: number;
}

export interface Result {
  won: boolean;
  bank: number;
  night: number;
  clock: number;
  tallies: Record<string, Tally>;
  packed: { kind: MemoryKind; worth: number; condition: number }[];
}

export interface Start {
  night: number;
  seed: number;
  v: number;
  layout: Placement[];
  memories: { kind: MemoryKind; worth: number }[];
}
