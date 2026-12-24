/** Keys and mouse, turned into what the player wants. */
export class Input {
  readonly down = new Set<string>();
  readonly pressed = new Set<string>();
  dx = 0;
  dy = 0;
  wheel = 0;
  sensitivity = 1;
  invert = false;
  onlock: (locked: boolean) => void = () => {};
  private readonly canvas: HTMLElement;

  constructor(canvas: HTMLElement) {
    this.canvas = canvas;
    addEventListener("keydown", (e) => {
      if (!this.locked) return;
      if (e.code === "Tab" || e.code === "Space" || (e.ctrlKey && e.code !== "KeyW")) e.preventDefault();
      if (!e.repeat) this.press(e.code);
    });
    addEventListener("keyup", (e) => this.down.delete(e.code));
    addEventListener("blur", () => this.down.clear());
    canvas.addEventListener("mousedown", (e) => {
      if (this.locked) this.press(`Mouse${e.button}`);
    });
    addEventListener("mouseup", (e) => this.down.delete(`Mouse${e.button}`));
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

  private press(code: string): void {
    this.down.add(code);
    this.pressed.add(code);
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

  hit(...codes: string[]): boolean {
    return codes.some((c) => this.pressed.has(c));
  }

  held(...codes: string[]): boolean {
    return codes.some((c) => this.down.has(c));
  }

  axis(minus: string[], plus: string[]): number {
    return (this.held(...plus) ? 1 : 0) - (this.held(...minus) ? 1 : 0);
  }

  /** Call once per frame, after everything has read it. */
  clear(): void {
    this.pressed.clear();
    this.dx = this.dy = this.wheel = 0;
  }
}
