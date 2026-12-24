import { type Action, type Binds, defaults } from "../settings.ts";

/** Keys that do the same as another unless the player has given them a job of their own. */
const ALSO: Record<string, Action> = {
  ArrowUp: "KeyW",
  ArrowDown: "KeyS",
  ArrowLeft: "KeyA",
  ArrowRight: "KeyD",
  ControlLeft: "KeyC",
};

/** Keys and mouse, turned into what the player wants. Everything past here knows actions, not keys. */
export class Input {
  private readonly down = new Set<Action>();
  private readonly pressed = new Set<Action>();
  dx = 0;
  dy = 0;
  wheel = 0;
  sensitivity = 1;
  invert = false;
  /** Actions that stay on until pressed again. */
  toggles = new Set<Action>();
  onlock: (locked: boolean) => void = () => {};
  private readonly canvas: HTMLElement;
  private keys = new Map<string, Action>();

  constructor(canvas: HTMLElement) {
    this.canvas = canvas;
    this.bind(defaults().binds);
    addEventListener("keydown", (e) => {
      if (!this.locked || /^F\d/.test(e.code)) return;
      e.preventDefault(); // no page searches, scrolling or saving in the middle of a chase
      if (!e.repeat) this.press(e.code);
    });
    addEventListener("keyup", (e) => this.lift(e.code));
    addEventListener("blur", () => this.down.clear());
    canvas.addEventListener("mousedown", (e) => {
      if (this.locked) this.press(`Mouse${e.button}`);
    });
    addEventListener("mouseup", (e) => {
      if (this.locked && e.button > 2) e.preventDefault(); // or the browser would go back a page
      this.lift(`Mouse${e.button}`);
    });
    canvas.addEventListener("contextmenu", (e) => e.preventDefault());
    addEventListener("mousemove", (e) => {
      if (!this.locked) return;
      // Some browsers send one wild jump when the pointer is captured.
      if (Math.abs(e.movementX) > 400 || Math.abs(e.movementY) > 400) return;
      this.dx += e.movementX;
      this.dy += e.movementY;
    });
    addEventListener("wheel", (e) => {
      if (this.locked) this.wheel += Math.sign(e.deltaY);
    });
    document.addEventListener("pointerlockchange", () => {
      if (!this.locked) this.down.clear();
      this.onlock(this.locked);
    });
  }

  bind(binds: Binds): void {
    this.keys = new Map(Object.entries(ALSO));
    for (const [action, key] of Object.entries(binds)) this.keys.set(key, action as Action);
    this.down.clear();
  }

  private press(key: string): void {
    const action = this.keys.get(key);
    if (!action) return;
    if (this.toggles.has(action) && this.down.delete(action)) return;
    this.down.add(action);
    this.pressed.add(action);
  }

  private lift(key: string): void {
    const action = this.keys.get(key);
    if (action && !this.toggles.has(action)) this.down.delete(action);
  }

  /** Ends a toggled action whose reason is gone; a key really held down is left alone. */
  release(action: Action): void {
    if (this.toggles.has(action)) this.down.delete(action);
  }

  get locked(): boolean {
    return document.pointerLockElement === this.canvas;
  }

  lock(): void {
    // Refused right after Escape; the pause screen stays and the next click works.
    Promise.resolve(this.canvas.requestPointerLock()).catch(() => {});
  }

  unlock(): void {
    if (this.locked) document.exitPointerLock();
  }

  hit(action: Action): boolean {
    return this.pressed.has(action);
  }

  held(action: Action): boolean {
    return this.down.has(action);
  }

  axis(minus: Action, plus: Action): number {
    return (this.held(plus) ? 1 : 0) - (this.held(minus) ? 1 : 0);
  }

  /** Call once per frame, after everything has read it. */
  clear(): void {
    this.pressed.clear();
    this.dx = this.dy = this.wheel = 0;
  }
}
