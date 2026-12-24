import type { Quality } from "./render/view.ts";

/** What a key does. Named after the key it is on until somebody moves it. */
export const ACTIONS = {
  KeyW: "walk forwards",
  KeyS: "walk backwards",
  KeyA: "step left",
  KeyD: "step right",
  ShiftLeft: "run (loud)",
  KeyC: "crouch (quiet)",
  Space: "jump",
  Mouse0: "carry",
  Mouse2: "use your tool",
  KeyR: "hold to say sorry to it",
  KeyE: "pick up a tool, ring the bell",
  KeyQ: "put the tool down",
  KeyF: "lamp on or off",
  KeyG: "wave and shout",
} as const;
export type Action = keyof typeof ACTIONS;
export type Binds = Record<Action, string>;

export interface Settings {
  volume: number;
  effects: number;
  music: number;
  /** Silent while the tab is in the background. */
  hush: boolean;
  captions: boolean;
  sensitivity: number;
  invert: boolean;
  carryToggle: boolean;
  crouchToggle: boolean;
  runToggle: boolean;
  binds: Binds;
  quality: Quality | "auto";
  fov: number;
  brightness: number;
  grain: boolean;
  rate: boolean;
  /** How much the picture shakes and bends, 0 to 1. */
  motion: number;
  bob: boolean;
  /** No flickering lights. */
  steady: boolean;
  text: number;
  hints: boolean;
}

/** Fresh every time, so nobody can change the originals. */
export function defaults(): Settings {
  const calm = globalThis.matchMedia?.("(prefers-reduced-motion: reduce)").matches ?? false;
  return {
    volume: 0.8,
    effects: 1,
    music: 0.7,
    hush: false,
    captions: false,
    sensitivity: 1,
    invert: false,
    carryToggle: false,
    crouchToggle: false,
    runToggle: false,
    binds: Object.fromEntries(Object.keys(ACTIONS).map((a) => [a, a])) as Binds,
    quality: "auto",
    fov: 60,
    brightness: 1,
    grain: true,
    rate: false,
    motion: calm ? 0.2 : 1,
    bob: !calm,
    steady: calm,
    text: 1,
    hints: true,
  };
}

/** What was saved, as far as it still makes sense: older versions and curious hands both leave surprises. */
export function restored(saved: unknown): Settings {
  const out = defaults();
  if (!saved || typeof saved !== "object") return out;
  const from = saved as Record<string, unknown>;
  for (const key of Object.keys(out) as (keyof Settings)[]) {
    if (key === "binds" || typeof from[key] !== typeof out[key]) continue;
    if (typeof from[key] === "number" && !Number.isFinite(from[key])) continue;
    if (key === "quality" && !["auto", "high", "medium", "low"].includes(from[key] as string)) continue;
    Object.assign(out, { [key]: from[key] });
  }
  const binds = (from.binds ?? {}) as Record<string, unknown>;
  const keys = Object.keys(ACTIONS).map((a) => (typeof binds[a] === "string" ? binds[a] : a));
  // Two actions on one key would leave one of them out of reach.
  if (new Set(keys).size === keys.length)
    out.binds = Object.fromEntries(Object.keys(ACTIONS).map((a, i) => [a, keys[i]])) as Binds;
  return out;
}

/** Puts an action on a key. Whatever was there takes the old key in exchange. */
export function rebind(binds: Binds, action: Action, key: string): Binds {
  const other = (Object.keys(binds) as Action[]).find((a) => binds[a] === key);
  return { ...binds, ...(other ? { [other]: binds[action] } : {}), [action]: key };
}

/** The settings in force. Read it as you go; only main.ts writes to it. */
export const prefs: Settings = defaults();

const NAMES: Record<string, string> = {
  Mouse0: "Left mouse",
  Mouse1: "Middle mouse",
  Mouse2: "Right mouse",
  Mouse3: "Mouse back",
  Mouse4: "Mouse forward",
  Space: "Space",
  ShiftLeft: "Shift",
  ShiftRight: "Right Shift",
  ControlLeft: "Ctrl",
  ControlRight: "Right Ctrl",
  AltLeft: "Alt",
  AltRight: "Right Alt",
  ArrowUp: "↑",
  ArrowDown: "↓",
  ArrowLeft: "←",
  ArrowRight: "→",
};
let layout: { get(code: string): string | undefined } | null = null;
// On a French keyboard the key a program calls Q has an A on it. Browsers that can tell, do.
const keyboard = (globalThis.navigator as { keyboard?: { getLayoutMap?: () => Promise<typeof layout> } })
  ?.keyboard;
keyboard?.getLayoutMap?.().then(
  (map) => (layout = map),
  () => {},
);

export function keyName(code: string): string {
  return (
    NAMES[code] ??
    layout?.get(code)?.toUpperCase() ??
    code.replace(/^(Key|Digit)/, "").replace(/([a-z])([A-Z])/g, "$1 $2")
  );
}
/** What to press for an action, as the player's keys are now. */
export const keyFor = (action: Action): string => keyName(prefs.binds[action]);
