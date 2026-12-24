import "@fontsource/caprasimo";
import "@fontsource/alegreya-sans/400.css";
import "@fontsource/alegreya-sans/700.css";
import "./ui.css";
import type { Member } from "../net/room.ts";
import { ACTIONS, type Action, defaults, keyFor, keyName, rebind, type Settings } from "../settings.ts";
import { type Handicap, type MemoryKind, NIGHT, QUOTA, type Result, type ToolKind } from "../sim/types.ts";

type Child = Node | string | null | undefined | false;
/** A DOM element. Text goes in as text, never as HTML, because names come from other people. */
export function el<K extends keyof HTMLElementTagNameMap>(
  tag: K,
  props: Record<string, unknown> = {},
  ...children: Child[]
): HTMLElementTagNameMap[K] {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) {
    if (key.startsWith("on")) node.addEventListener(key.slice(2), value as EventListener);
    else if (key === "class") node.className = value as string;
    else if (key in node) (node as unknown as Record<string, unknown>)[key] = value;
    else node.setAttribute(key, String(value));
  }
  node.append(...children.filter((c): c is Node | string => !!c));
  return node;
}

export const MEMORY_NAMES: Record<MemoryKind, [string, string]> = {
  photo: ["The school photo", "the year of the haircut"],
  trophy: ["Second place", "out of two"],
  goldfish: ["Mr. Bubbles", "he was only sleeping"],
  globe: ["The first kiss", "it snowed; she left"],
  phone: ["One new message", "he never listened to it"],
  cake: ["The birthday nobody came to", "carry it level"],
  jack: ["The clown", "it knows when you are not looking"],
  postbox: ["Everything he never sent", "heavy with it"],
  clock: ["Father's clock", "still ticking"],
  piano: ["Seven years of lessons", "bring friends"],
  horse: ["The horse", "it was never this big"],
};

export const TOOL_NAMES: Record<ToolKind, [string, string]> = {
  belittler: ["The Belittler", "talks things down to size"],
  gulp: ["Gulp", "swallows; hold to suck, click to spit"],
  upsy: ["Upsy-Daisy", "ties a balloon to it"],
};

export const WRONGS: Record<Handicap, [string, string]> = {
  tiny: ["Tiny", "small, weak and hard to see"],
  flipped: ["Upside down", "you walk on your hands now"],
  swapped: ["Back to front", "forwards is backwards"],
  squeaky: ["Squeaky", "crouch, or everyone hears you"],
};

type Tab = "Sound" | "Picture" | "Controls" | "Comfort";

const EYE = `<svg viewBox="0 0 132 74" aria-hidden="true"><defs><clipPath id="lidclip"><path id="opening" d="M6 40Q66 40 126 40Q66 40 6 40Z"/></clipPath></defs>
<g clip-path="url(#lidclip)"><rect width="132" height="74" fill="#f7ead0"/><circle id="iris" cx="66" cy="38" r="17" fill="#4d7a63"/><circle id="pupil" cx="66" cy="38" r="8" fill="#17111c"/></g>
<path id="upper" d="M6 40Q66 70 126 40" fill="none" stroke="#f7ead0" stroke-width="5" stroke-linecap="round"/><path id="lower" d="" fill="none" stroke="#f7ead0" stroke-width="3.5" stroke-linecap="round"/><g id="lashes" stroke="#f7ead0" stroke-width="4" stroke-linecap="round"></g></svg>`;
const WINK = `<svg viewBox="0 0 48 30" fill="none" stroke="currentColor" stroke-width="4" stroke-linecap="round" aria-hidden="true"><path d="M4 8Q24 26 44 8M11 17l-4 6M24 20v7M37 17l4 6"/></svg>`;

export class Ui {
  readonly root = document.getElementById("ui")!;
  onhover: () => void = () => {};
  onclick: () => void = () => {};
  private hud: Record<string, HTMLElement> = {};
  private shown: Record<string, string> = {};
  private menu: HTMLElement | null = null;
  private overlay: HTMLElement[] = [];
  private card: HTMLElement | null = null;
  private tab: Tab = "Sound";
  private back: (() => void) | null = null;

  constructor() {
    this.root.addEventListener(
      "mouseover",
      (e) =>
        (e.target as Element).closest("button") &&
        !(e.relatedTarget as Element | null)?.closest?.("button") &&
        this.onhover(),
    );
    this.root.addEventListener("click", (e) => (e.target as Element).closest("button") && this.onclick());
    addEventListener("keydown", (e) => {
      if (e.code !== "Escape" || !this.back || document.pointerLockElement) return;
      e.preventDefault();
      this.back();
    });
  }

  // --- loading and menu -----------------------------------------------------------------------------
  loading(): (part: number) => void {
    const bar = el("i");
    const box = el("div", { id: "loading" }, el("h1", {}, "Dream Movers"), el("div", { class: "bar" }, bar));
    this.root.append(box);
    return (part) => {
      bar.style.width = `${Math.round(part * 100)}%`;
      if (part < 1) return;
      box.style.opacity = "0";
      setTimeout(() => box.remove(), 800);
    };
  }

  showMenu(o: {
    name: string;
    code: string;
    host: (name: string) => void;
    join: (name: string, code: string) => void;
    settings: () => void;
    help: () => void;
  }): void {
    this.clearMenu();
    const name = el("input", {
      class: "field",
      value: o.name,
      maxLength: 16,
      placeholder: "Your name",
      "aria-label": "Your name",
      spellcheck: false,
    });
    const code = el("input", {
      class: "field code",
      value: o.code,
      maxLength: 5,
      placeholder: "Code",
      "aria-label": "Room code",
      spellcheck: false,
      autocapitalize: "characters",
    });
    const who = () => name.value.trim() || "Somebody";
    const join = () =>
      code.value.trim().length === 5 ? o.join(who(), code.value.trim().toUpperCase()) : code.focus();
    code.addEventListener("keydown", (e) => e.key === "Enter" && join());
    this.menu = el(
      "div",
      {},
      el("div", { class: "shade", style: "position:absolute" }),
      el(
        "section",
        { id: "menu", style: "position:absolute" },
        el("h1", {}, el("span", {}, "Dream"), el("span", {}, "Movers")),
        el(
          "p",
          {},
          "Mr. Pim cannot sleep for bad memories. Carry them out before morning, and try not to wake him.",
        ),
        name,
        el("button", { class: "plank", onclick: () => o.host(who()) }, "Open a van"),
        el("div", { class: "row" }, code, el("button", { class: "plank quiet", onclick: join }, "Join")),
        el(
          "div",
          { class: "row" },
          el("button", { class: "plank quiet", onclick: o.help }, "How to play"),
          el("button", { class: "plank quiet", onclick: o.settings }, "Settings"),
        ),
      ),
    );
    this.menu.style.inset = "0";
    this.root.append(this.menu);
    if (o.code) name.focus();
  }

  clearMenu(): void {
    this.menu?.remove();
    this.menu = null;
  }

  busy(on: boolean): void {
    for (const b of this.menu?.querySelectorAll("button") ?? []) b.disabled = on;
  }

  showLobby(o: {
    code: string;
    host: boolean;
    night: number;
    members: Member[];
    me: string;
    at: (i: number) => { x: number; y: number };
    start: () => void;
    face: (by: number) => void;
    leave: () => void;
    settings: () => void;
    link: string;
  }): void {
    this.clearMenu();
    const copy = el(
      "button",
      {
        class: "plank quiet",
        onclick: () =>
          navigator.clipboard.writeText(o.link).then(
            () => (copy.textContent = "Link copied"),
            () => (copy.textContent = o.link),
          ),
      },
      "Copy invite link",
    );
    const cards = o.members.map((m, i) => {
      const { x, y } = o.at(i);
      const mine = m.id === o.me;
      return el(
        "div",
        { class: "namecard", style: `left:${x}px;top:${y}px` },
        el(
          "div",
          {},
          mine &&
            el("button", { class: "arrow", "aria-label": "Previous face", onclick: () => o.face(-1) }, "‹"),
          m.name,
          mine && el("button", { class: "arrow", "aria-label": "Next face", onclick: () => o.face(1) }, "›"),
        ),
        el("small", {}, i === 0 ? "drives the van" : mine ? "you" : "movers' mate"),
      );
    });
    const wait = o.host ? null : el("span", {}, "Waiting for the driver…");
    this.menu = el(
      "div",
      { id: "lobby" },
      el(
        "header",
        {},
        el("div", {}, o.night > 1 ? `Night ${o.night} · tell friends this code` : "Tell friends this code"),
        el("div", { class: "big codeword" }, o.code),
      ),
      ...cards,
      el(
        "footer",
        {},
        o.host && el("button", { class: "plank", id: "go", onclick: o.start }, "Start the night"),
        wait,
        copy,
        el("button", { class: "plank quiet", onclick: o.settings }, "Settings"),
        el("button", { class: "plank quiet", onclick: o.leave }, "Leave"),
      ),
    );
    this.root.append(this.menu);
  }

  // --- sheets over the game ---------------------------------------------------------------------------
  private sheet(...children: Child[]): HTMLElement {
    const back = el("div", { id: "pause-back" });
    const paper = el("div", { class: "sheet", role: "dialog" }, ...children);
    this.overlay.push(back, paper);
    this.root.append(back, paper);
    return paper;
  }

  closeSheets(): void {
    for (const node of this.overlay) node.remove();
    this.overlay = [];
    this.back = null;
  }

  get sheetOpen(): boolean {
    return this.overlay.length > 0;
  }

  help(done: () => void): void {
    this.closeSheets();
    this.sheet(
      el("h2", {}, "How to play"),
      el(
        "p",
        {},
        `Carry bad memories out to the van. Forty winks' worth lets Mr. Pim sleep; then ring the bell by the van to go home, or stay for more. At seven the alarm rings and it is over.`,
      ),
      el(
        "p",
        {},
        "Knocks chip winks off a memory and stir him. The more he stirs, the more the rooms trade places. And the Lodger wants everything left exactly where it was. He hears noise and sees what his lamp lights: crouch with your lamp off, or run for the van. Whoever he catches comes back by parcel, wrong in some way.",
      ),
      el("p", {}, "Tools hold grudges. Watch the eyebrows, and say sorry before they bite."),
      this.keys(),
      el("div", { class: "buttons" }, el("button", { class: "plank", onclick: done }, "Right you are")),
    );
    this.back = done;
  }

  /** What every key does now, wherever the player has put it. */
  private keys(): HTMLElement {
    const walk = (["KeyW", "KeyA", "KeyS", "KeyD"] as const).map(keyFor);
    const rest = (Object.keys(ACTIONS) as Action[]).slice(4);
    const line = (keys: string[], what: string) =>
      el("div", {}, ...keys.map((k) => el("b", {}, k)), ` ${what}`);
    return el(
      "div",
      { class: "keys" },
      line(walk, "walk"),
      ...rest.map((a) => line([keyFor(a)], a === "Mouse0" ? "hold to carry" : ACTIONS[a])),
      line(["Wheel"], "carry nearer or farther"),
    );
  }

  settings(s: Settings, change: (s: Settings) => void, done: () => void): void {
    this.closeSheets();
    const now = { ...s };
    const put = (part: Partial<Settings>) => change(Object.assign(now, part));
    const again = () => this.settings(now, change, done);
    type Key<T> = { [K in keyof Settings]: Settings[K] extends T ? K : never }[keyof Settings];
    let made = 0;
    const row = (label: string, control: HTMLElement, about = "", extra: Child = null) => {
      control.id = `set${made++}`;
      return [
        el("label", { htmlFor: control.id }, label, about && el("small", {}, about)),
        el("div", {}, control, extra),
      ];
    };
    const percent = (v: number) => `${Math.round(v * 100)}%`;
    const slide = (
      label: string,
      key: Key<number>,
      [min, max, step]: [number, number, number],
      about = "",
      show = percent,
    ) => {
      const value = el("output", {}, show(now[key]));
      return row(
        label,
        el("input", {
          type: "range",
          min,
          max,
          step,
          value: String(now[key]),
          oninput: (e: Event) => {
            put({ [key]: Number((e.target as HTMLInputElement).value) });
            value.textContent = show(now[key]);
          },
        }),
        about,
        value,
      );
    };
    const tick = (label: string, key: Key<boolean>, about = "") =>
      row(
        label,
        el("input", {
          type: "checkbox",
          checked: now[key],
          onchange: (e: Event) => put({ [key]: (e.target as HTMLInputElement).checked }),
        }),
        about,
      );
    const choose = (label: string, key: "carryToggle" | "crouchToggle" | "runToggle") => {
      const pick = el(
        "select",
        { onchange: () => put({ [key]: pick.value === "press" }) },
        el("option", { value: "hold", selected: !now[key] }, "Hold the key"),
        el("option", { value: "press", selected: now[key] }, "Press once, press again"),
      );
      return row(label, pick);
    };
    const quality = el(
      "select",
      { onchange: () => put({ quality: quality.value as Settings["quality"] }) },
      ...[
        ["auto", "Automatic"],
        ["high", "High"],
        ["medium", "Medium"],
        ["low", "Low"],
      ].map(([value, label]) => el("option", { value, selected: now.quality === value }, label)),
    );
    const full = el("input", {
      type: "checkbox",
      checked: !!document.fullscreenElement,
      onchange: () => void fullscreen(full.checked).then(() => (full.checked = !!document.fullscreenElement)),
    });
    const pages: Record<Tab, () => Child[]> = {
      Sound: () => [
        ...slide("Everything", "volume", [0, 1, 0.05]),
        ...slide("Sounds", "effects", [0, 1, 0.05]),
        ...slide("Music", "music", [0, 1, 0.05]),
        ...tick("Captions", "captions", "Writes down important sounds, with an arrow to where they are"),
        ...tick("Quiet in the background", "hush", "Silent while you look at another tab"),
      ],
      Picture: () => [
        ...row("Detail", quality, "Automatic steps down if your computer struggles"),
        ...row("Full screen", full),
        ...slide("Field of view", "fov", [50, 85, 1], "", (v) => `${v}°`),
        ...slide("Brightness", "brightness", [0.6, 1.8, 0.05]),
        ...tick("Film grain", "grain"),
        ...tick("Show frame rate", "rate"),
      ],
      Controls: () => [
        ...slide("Mouse speed", "sensitivity", [0.1, 3, 0.05]),
        ...tick("Mouse up looks down", "invert"),
        ...choose("Carrying", "carryToggle"),
        ...choose("Crouching", "crouchToggle"),
        ...choose("Running", "runToggle"),
        el("p", { class: "muted wide" }, "Click a key to change it. If it is taken, the two swap."),
        el(
          "div",
          { class: "binds wide" },
          ...(Object.keys(ACTIONS) as Action[]).map((action) => {
            const button = el(
              "button",
              {
                class: `key ${now.binds[action] === action ? "" : "moved"}`,
                "aria-label": `${ACTIONS[action]}: ${keyName(now.binds[action])}`,
                onclick: () => {
                  button.textContent = "Press a key…";
                  button.classList.add("waiting");
                  nextKey((key) => {
                    if (key) put({ binds: rebind(now.binds, action, key) });
                    again();
                  });
                },
              },
              keyName(now.binds[action]),
            );
            return el("div", {}, button, el("span", {}, ACTIONS[action]));
          }),
        ),
      ],
      Comfort: () => [
        ...slide("Shaking and bending", "motion", [0, 1, 0.05], "How much fright moves the picture"),
        ...tick("Head bobs while walking", "bob"),
        ...tick("Steady lights", "steady", "Lamps never flicker, not even in a night terror"),
        ...slide("Text size", "text", [0.8, 1.5, 0.05]),
        ...tick("Key hints", "hints", "Reminders beside your tool and whatever you carry"),
      ],
    };
    this.sheet(
      el("h2", {}, "Settings"),
      el(
        "div",
        { class: "tabs", role: "tablist" },
        ...(Object.keys(pages) as Tab[]).map((name) =>
          el(
            "button",
            {
              role: "tab",
              "aria-selected": name === this.tab,
              onclick: () => {
                this.tab = name;
                again();
              },
            },
            name,
          ),
        ),
      ),
      el("div", { class: "options", role: "tabpanel", "aria-label": this.tab }, ...pages[this.tab]()),
      el(
        "div",
        { class: "buttons" },
        el("button", { class: "plank", onclick: done }, "Done"),
        el(
          "button",
          {
            class: "plank quiet",
            onclick: () => {
              put(defaults());
              again();
            },
          },
          "Put everything back",
        ),
      ),
    );
    this.back = done;
  }

  pause(o: { code: string; resume: () => void; settings: () => void; leave: () => void }): void {
    this.closeSheets();
    this.sheet(
      el("h2", {}, "Tea break"),
      el("p", { class: "muted" }, `The night goes on without you. Room code: ${o.code}`),
      this.keys(),
      el(
        "div",
        { class: "buttons" },
        el("button", { class: "plank", id: "resume", onclick: o.resume }, "Back to work"),
        el("button", { class: "plank quiet", onclick: o.settings }, "Settings"),
        el("button", { class: "plank quiet", onclick: o.leave }, "Leave"),
      ),
    );
  }

  result(r: Result, members: Map<string, Member>, host: boolean, next: () => void, leave: () => void): void {
    this.closeSheets();
    this.hideHud();
    const rows = r.packed.map((p) =>
      el(
        "tr",
        {},
        el(
          "td",
          {},
          MEMORY_NAMES[p.kind][0],
          p.condition < 0.7 ? el("span", { class: "muted" }, " (some damage)") : null,
        ),
        el("td", {}, String(p.worth)),
      ),
    );
    const hour = 23 + (r.clock / NIGHT) * 8;
    const people = Object.entries(r.tallies).map(([id, t]) => ({
      name: members.get(id)?.name ?? "Somebody who left",
      ...t,
    }));
    const top = (key: "packed" | "broken" | "caught" | "backfired" | "sorry", least: number) => {
      const best = people.reduce((a, b) => (b[key] > a[key] ? b : a));
      return best[key] >= least ? best : null;
    };
    const awards: [string, string][] = [];
    const add = (p: { name: string } | null, text: (p: never) => string) =>
      p && awards.push([p.name, text(p as never)]);
    add(top("packed", 1), (p: { packed: number }) => `carried the most: ${Math.round(p.packed)} winks`);
    add(
      top("broken", 2),
      (p: { broken: number }) => `owes the firm ${Math.round(p.broken)} winks in breakages`,
    );
    add(
      top("caught", 1),
      (p: { caught: number }) => `came back by parcel ${p.caught === 1 ? "once" : `${p.caught} times`}`,
    );
    add(
      top("backfired", 1),
      (p: { backfired: number }) =>
        `was bitten by a tool ${p.backfired === 1 ? "once" : `${p.backfired} times`}`,
    );
    add(top("sorry", 4), () => "has the nicest manners");
    this.sheet(
      el("div", { class: `stamp ${r.won ? "good" : ""}` }, r.won ? "ASLEEP" : "WIDE AWAKE"),
      el("h2", {}, r.won ? "Forty winks" : "Not a wink"),
      el(
        "p",
        { class: "muted" },
        `Mr. W. Pim · night ${r.night} · finished at ${(Math.floor(hour) % 24 || 24) % 24}:${String(Math.floor((hour % 1) * 60)).padStart(2, "0")}`,
      ),
      el(
        "table",
        {},
        ...(rows.length ? rows : [el("tr", {}, el("td", {}, "Nothing whatsoever"), el("td", {}, "0"))]),
        el("tr", { class: "total" }, el("td", {}, `Winks (${QUOTA} needed)`), el("td", {}, String(r.bank))),
      ),
      el(
        "div",
        { class: "awards" },
        ...awards.map(([name, text]) => el("div", {}, el("b", {}, name), ` ${text}.`)),
      ),
      el(
        "div",
        { class: "buttons" },
        host
          ? el("button", { class: "plank", id: "next", onclick: next }, r.won ? "Next night" : "Try again")
          : el("span", { class: "muted" }, "Waiting for the driver…"),
        el("button", { class: "plank quiet", onclick: leave }, "Leave"),
      ),
    );
  }

  /** A black card with words on it; null fades it away. */
  black(title: string | null, text = ""): void {
    if (title === null) {
      const old = this.card;
      this.card = null;
      if (old) {
        old.style.opacity = "0";
        setTimeout(() => old.remove(), 500);
      }
      return;
    }
    this.card?.remove();
    this.card = el("div", { id: "card" }, el("h2", {}, title), el("p", {}, text));
    this.root.append(this.card);
  }

  error(text: string): void {
    document.getElementById("error")?.remove();
    const box = el("div", { id: "error", role: "alert" }, text);
    this.root.append(box);
    setTimeout(() => box.remove(), 6000);
  }

  // --- what you see while working ---------------------------------------------------------------------
  showHud(): void {
    this.hideHud();
    this.shown = {};
    const parts = Object.fromEntries(
      [
        "cross",
        "winks",
        "eye",
        "clock",
        "prompt",
        "toasts",
        "wrongs",
        "tool",
        "breath",
        "float",
        "captions",
      ].map((id) => [id, el("div", { id })]),
    );
    parts.winks.innerHTML = `${WINK}<span class="big">0</span><span class="of">of ${QUOTA} winks</span>`;
    parts.eye.innerHTML = EYE;
    parts.breath.append(el("i"));
    this.hud = { ...parts, root: el("div", { id: "hud" }, ...Object.values(parts)) };
    this.root.prepend(this.hud.root);
  }

  hideHud(): void {
    this.hud.root?.remove();
    this.hud = {};
  }

  /** Only touches the page when something it shows has changed. */
  private once(key: string, value: string, apply: (node: HTMLElement) => void): void {
    if (this.shown[key] === value || !this.hud.root) return;
    this.shown[key] = value;
    apply(this.hud[key.split(":")[0]]);
  }

  gauge(o: {
    bank: number;
    stir: number;
    clock: number;
    terror: boolean;
    time: number;
    breath: number;
    aim: boolean;
  }): void {
    this.once("winks", String(o.bank), (n) => {
      n.querySelector(".big")!.textContent = String(o.bank);
      n.classList.toggle("done", o.bank >= QUOTA);
      n.classList.remove("bump");
      void n.offsetWidth;
      if (o.bank) n.classList.add("bump");
    });
    const mins = Math.floor((o.clock * 8 * 60) / 5) * 5;
    const hour = (23 + Math.floor(mins / 60)) % 24;
    this.once("clock", `${hour}:${String(mins % 60).padStart(2, "0")}`, (n) => {
      n.textContent = this.shown.clock;
      n.classList.toggle("late", o.clock > 0.85);
    });
    // The eye opens as he stirs. Shut below a fifth: he is well away.
    const open = o.terror ? 1.12 : Math.max(0, (o.stir - 14) / 86);
    const twitch = open > 0.25 && Math.sin(o.time * 1.7) * Math.sin(o.time * 4.3) > 0.86 ? 0.4 : 1;
    const lift = Math.round(open * twitch * 40);
    const look = Math.round(open > 0.3 ? Math.sin(o.time * 0.8) * 14 : 0);
    this.once("eye", `${lift}|${look}|${o.terror}`, (n) => {
      const y = 46 - lift * 1.35;
      const low = 46 + lift * 0.6 + (lift < 2 ? 14 : 0);
      n.querySelector("#opening")!.setAttribute("d", `M6 40Q66 ${lift < 2 ? low : y} 126 40Q66 ${low} 6 40Z`);
      n.querySelector("#upper")!.setAttribute("d", `M6 40Q66 ${lift < 2 ? low : y} 126 40`);
      n.querySelector("#lower")!.setAttribute("d", lift < 2 ? "" : `M6 40Q66 ${low} 126 40`);
      for (const id of ["#iris", "#pupil"]) n.querySelector(id)!.setAttribute("cx", String(66 + look));
      n.querySelector("#iris")!.setAttribute("fill", o.terror ? "#c22b1c" : "#4d7a63");
      const bend = lift < 2 ? 1 : -1;
      const top = lift < 2 ? low : y;
      n.querySelector("#lashes")!.innerHTML = [-2, -1, 0, 1, 2]
        .map((i) => {
          const x = 66 + i * 21;
          const at = 40 + (top - 40) * 0.5 * (1 - ((i * 21) / 60) ** 2);
          return `<path d="M${x} ${at + bend * 3}l${i * 3.4} ${bend * 9}"/>`;
        })
        .join("");
    });
    this.once("breath", String(Math.round(o.breath * 50)), (n) => {
      (n.firstChild as HTMLElement).style.width = `${o.breath * 100}%`;
      n.style.opacity = o.breath > 0.98 ? "0" : "0.85";
    });
    this.once("cross", String(o.aim), (n) => n.classList.toggle("aim", o.aim));
  }

  /** What the crosshair is on; low keeps clear of whatever is being carried. */
  prompt(lines: [string, string][], under = "", low = false): void {
    this.once("prompt", JSON.stringify([lines, under, low]), (n) => {
      n.classList.toggle("low", low);
      n.replaceChildren(
        ...lines.map(([key, text]) => el("div", {}, key && el("b", {}, key), ` ${text}`)),
        under && el("small", {}, under),
      );
    });
  }

  tool(kind: ToolKind | null, grudge: number, full: boolean, hints: [string, string][] = []): void {
    const mood = full
      ? "has something in its mouth"
      : grudge < 25
        ? "in a good mood"
        : grudge < 45
          ? "a bit put out"
          : grudge < 70
            ? "cross with you"
            : "about to bite";
    this.once("tool", `${kind}|${mood}|${hints.join()}`, (n) =>
      n.replaceChildren(
        ...(kind
          ? ([
              el("div", { class: "big" }, TOOL_NAMES[kind][0]),
              el("div", { class: `mood ${grudge >= 45 && !full ? "cross" : ""}` }, mood),
              hints.length > 0 &&
                el(
                  "div",
                  { class: "hints" },
                  ...hints.map(([key, what]) => el("span", {}, el("b", {}, key), ` ${what}`)),
                ),
            ].filter(Boolean) as Node[])
          : []),
      ),
    );
  }

  wrongs(list: Handicap[], tiny: boolean): void {
    const all: Handicap[] = tiny && !list.includes("tiny") ? [...list, "tiny"] : list;
    this.once("wrongs", all.join(), (n) =>
      n.replaceChildren(...all.map((w) => el("div", {}, WRONGS[w][0], el("small", {}, WRONGS[w][1])))),
    );
  }

  toast(text: string, kind: "" | "good" | "bad" = ""): void {
    const box = this.hud.toasts;
    if (!box) return;
    if (box.lastElementChild?.textContent === text) return;
    const line = el("div", { class: `toast ${kind}`, role: "status" }, text);
    box.append(line);
    while (box.children.length > 3) box.firstChild!.remove();
    setTimeout(() => line.remove(), 4200);
  }

  /** A sound in words. Hearing it again keeps the line up and turns its arrow. */
  caption(text: string, arrow: string): void {
    const box = this.hud.captions;
    if (!box) return;
    let line = [...box.children].find((n) => n.getAttribute("data-text") === text) as HTMLElement | undefined;
    if (!line) {
      line = el("div", { "data-text": text });
      box.append(line);
      while (box.children.length > 4) box.firstChild!.remove();
    }
    line.replaceChildren(el("i", {}, arrow), text);
    clearTimeout(Number(line.dataset.timer));
    const mine = line;
    line.dataset.timer = String(setTimeout(() => mine.remove(), 2600));
  }

  setText(size: number): void {
    document.documentElement.style.fontSize = `${size * 100}%`;
  }

  rate(fps: number | null): void {
    const old = document.getElementById("rate");
    if (fps === null) {
      old?.remove();
      return;
    }
    const box = old ?? el("div", { id: "rate" });
    if (!old) this.root.append(box);
    box.textContent = `${fps} fps`;
  }

  /** Winks gained or lost, floating up from where it happened. */
  number(text: string, x: number, y: number, gain: boolean): void {
    if (!this.hud.float) return;
    const n = el("div", { class: `lost ${gain ? "gain" : ""}`, style: `left:${x}px;top:${y}px` }, text);
    this.hud.float.append(n);
    setTimeout(() => n.remove(), 1300);
  }
}

/** Waits for one key or mouse button; Escape gives null. */
function nextKey(then: (key: string | null) => void): void {
  const stop = new AbortController();
  const finish = (e: Event, key: string | null) => {
    e.preventDefault();
    e.stopImmediatePropagation();
    stop.abort();
    then(key);
  };
  const on = { capture: true, signal: stop.signal };
  addEventListener(
    "keydown",
    (e) => {
      if (e.code === "Escape") finish(e, null);
      else if (e.code && !/^(F\d+|Meta.*|Tab)$/.test(e.code)) finish(e, e.code);
    },
    on,
  );
  addEventListener(
    "mousedown",
    (e) => {
      // The click and the menu that follow belong to this press, not to what is under it.
      const over = new AbortController();
      const swallow = (after: Event) => {
        after.preventDefault();
        after.stopImmediatePropagation();
        if (after.type === "mouseup") setTimeout(() => over.abort(), 30);
      };
      for (const kind of ["mouseup", "click", "auxclick", "contextmenu"])
        addEventListener(kind, swallow, { capture: true, signal: over.signal });
      finish(e, `Mouse${e.button}`);
    },
    on,
  );
}

async function fullscreen(on: boolean): Promise<void> {
  try {
    if (!on) return await document.exitFullscreen();
    await document.documentElement.requestFullscreen();
    // Where the browser allows it, Ctrl and W together no longer close the game.
    const keys = navigator as { keyboard?: { lock?: (codes: string[]) => Promise<void> } };
    await keys.keyboard?.lock?.(["KeyW", "KeyR", "KeyS", "KeyD"]);
  } catch {
    // Refused, or there is no such thing here: the tick box shows how it really is.
  }
}
