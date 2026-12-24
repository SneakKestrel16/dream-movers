import { Sound } from "./audio/sound.ts";
import { type Assets, loadAssets } from "./game/assets.ts";
import { Host } from "./game/host.ts";
import { Input } from "./game/input.ts";
import { Lobby } from "./game/lobby.ts";
import { Round } from "./game/round.ts";
import { Room, type ToGuest } from "./net/room.ts";
import { LocalTransport, PeerTransport } from "./net/transport.ts";
import { type Quality, View } from "./render/view.ts";
import { type Action, prefs, restored, type Settings } from "./settings.ts";
import type { Start } from "./sim/types.ts";
import { Ui } from "./ui/ui.ts";

const query = new URLSearchParams(location.search);
const local = ["localhost", "127.0.0.1", "[::1]"].includes(location.hostname);
const view = new View(document.getElementById("view") as HTMLCanvasElement);
const ui = new Ui();
const sound = new Sound();
const input = new Input(view.canvas);

function stored<T extends object>(key: string, fallback: T): T {
  try {
    return { ...fallback, ...JSON.parse(localStorage.getItem(key) ?? "{}") };
  } catch {
    return fallback;
  }
}
const save = (key: string, value: object) => {
  try {
    localStorage.setItem(key, JSON.stringify(value));
  } catch {
    // Private windows may refuse; the game works without.
  }
};
let settings = restored(stored("dream-movers-settings", {}));
const mine = stored("dream-movers-me", { name: "", face: Math.floor(Math.random() * 4) });

let assets: Assets;
let lobby: Lobby | null = null;
let round: Round | null = null;
let host: Host | null = null;
let room: Room | null = null;
let quality: Quality = "high";

// --- settings --------------------------------------------------------------------------------------------
function apply(s: Settings): void {
  settings = s;
  Object.assign(prefs, s);
  save("dream-movers-settings", s);
  loudness();
  input.sensitivity = s.sensitivity;
  input.invert = s.invert;
  input.toggles = new Set<Action>([
    ...(s.carryToggle ? ["Mouse0" as const] : []),
    ...(s.crouchToggle ? ["KeyC" as const] : []),
    ...(s.runToggle ? ["ShiftLeft" as const] : []),
  ]);
  input.bind(s.binds);
  view.setQuality(s.quality === "auto" ? quality : s.quality);
  view.setLook(s.brightness, s.grain);
  ui.setText(s.text);
  if (!s.rate) ui.rate(null);
}

function loudness(): void {
  const quiet = settings.hush && document.hidden;
  sound.setVolumes(quiet ? 0 : settings.volume, settings.music, settings.effects);
}
document.addEventListener("visibilitychange", loudness);

/** Pictures a second, twice a second, for whoever wants to know. */
const rate = { ms: 0, frames: 0 };
function count(ms: number): void {
  if (!settings.rate) return;
  rate.ms += ms;
  rate.frames++;
  if (rate.ms < 500) return;
  ui.rate(Math.round((rate.frames * 1000) / rate.ms));
  rate.ms = rate.frames = 0;
}

/** Automatic picture: steps down when frames come slowly, and never back up, or it would swing. */
const pace = { slow: 0, frames: 0 };
function watch(ms: number): void {
  if (settings.quality !== "auto" || quality === "low" || ms > 250 || document.hidden) return;
  pace.frames++;
  if (ms > 21) pace.slow++;
  if (pace.frames < 150) return;
  if (pace.slow > 60) {
    quality = quality === "high" ? "medium" : "low";
    view.setQuality(quality);
  }
  pace.frames = pace.slow = 0;
}

// --- moving between screens --------------------------------------------------------------------------------
function menu(code = ""): void {
  endRound();
  room?.leave();
  room = null;
  history.replaceState(null, "", location.pathname + (query.get("net") ? `?net=${query.get("net")}` : ""));
  lobby ??= new Lobby(view, assets);
  lobby.show([]);
  const again = () => menu(code);
  ui.closeSheets();
  ui.showMenu({
    name: mine.name,
    code,
    host: (name) => void enter(name, null),
    join: (name, to) => void enter(name, to),
    settings: () => ui.settings(settings, apply, again),
    help: () => ui.help(again),
  });
}

async function enter(name: string, code: string | null): Promise<void> {
  sound.wake();
  mine.name = name;
  save("dream-movers-me", mine);
  ui.busy(true);
  const next = new Room(query.get("net") === "local" ? new LocalTransport() : new PeerTransport());
  try {
    await (code ? next.join(code, name, mine.face) : next.host(name, mine.face));
  } catch (error) {
    next.leave();
    ui.busy(false);
    ui.error(error instanceof Error ? error.message : "That did not work.");
    return;
  }
  room = next;
  room.onroster = () => {
    if (!round) waiting();
  };
  room.onguest = guest;
  room.onlost = (why) => {
    room = null;
    menu();
    ui.error(why);
  };
  if (room.isHost) waiting();
}

function waiting(): void {
  if (!room || room.members.size === 0) return;
  const crew = [...room.members.values()];
  lobby ??= new Lobby(view, assets);
  lobby.show(crew);
  const link = `${location.origin}${location.pathname}?${query.get("net") ? `net=${query.get("net")}&` : ""}room=${room.code}`;
  const face = (by: number) => {
    const taken = new Set(crew.filter((m) => m.id !== room!.id).map((m) => m.face));
    let f = crew.find((m) => m.id === room!.id)!.face;
    do f = (f + by + 4) % 4;
    while (taken.has(f));
    mine.face = f;
    save("dream-movers-me", mine);
    room!.setFace(f);
  };
  ui.showLobby({
    code: room.code,
    host: room.isHost,
    night: room.night,
    members: crew,
    me: room.id,
    at: lobby.at,
    start: begin,
    face,
    leave: () => menu(),
    link,
    settings: () => ui.settings(settings, apply, () => ui.closeSheets()),
  });
}

/** Host only: start tonight's sim and tell the guests. */
function begin(): void {
  if (!room?.isHost) return;
  const seed = Number(query.get("seed")) || crypto.getRandomValues(new Uint32Array(1))[0];
  console.info(`[night] ${room.night}, seed ${seed}`);
  room.playing = true;
  endRound();
  host = new Host(assets.R, assets.shapes, assets.things, room, seed);
  room.all({ t: "start", start: host.start });
  play(host.start);
  const now = host;
  now.onsnap = (s) => round?.onsnap(s);
  now.onevents = (list) => {
    for (const e of list) round?.onevent(e);
  };
}

function guest(m: ToGuest): void {
  if (m.t === "start") {
    endRound();
    play(m.start);
  } else if (m.t === "snap") round?.onsnap(m.s);
  else if (m.t === "ev") for (const e of m.list) round?.onevent(e);
}

function play(start: Start): void {
  const net = room!;
  lobby?.stop();
  lobby = null;
  ui.clearMenu();
  ui.closeSheets();
  const h = host;
  round = new Round(
    view,
    assets,
    input,
    sound,
    ui,
    net,
    start,
    {
      report: (r) => (h ? h.report(r) : net.tell({ t: "s", r }, true)),
      act: (act) => (h ? h.act(act) : net.tell({ t: "act", act })),
      every: h ? 0 : 1 / 30,
    },
    settings.quality !== "low" && quality !== "low",
  );
  round.onend = (result) => {
    input.unlock();
    if (net.isHost && result.won) net.night++;
    net.playing = false;
    setTimeout(() => {
      if (room !== net || !round) return;
      ui.result(result, net.members, net.isHost, begin, () => menu());
    }, 1600);
  };
  ui.black(
    start.night > 1 ? `Night ${start.night}` : "Eleven o'clock",
    "Mr. Pim is asleep. Carry forty winks of bad memories to the van.",
  );
  setTimeout(() => ui.black(null), 2400);
  input.lock();
}

function endRound(): void {
  round?.stop();
  round = null;
  host?.stop();
  host = null;
  ui.closeSheets();
}

function pause(): void {
  if (!round || ui.sheetOpen) return;
  round.paused = true;
  const back = () => {
    ui.closeSheets();
    input.lock();
  };
  const show = () =>
    ui.pause({
      code: room!.code,
      resume: back,
      settings: () => ui.settings(settings, apply, show),
      leave: () => menu(),
    });
  show();
}

input.onlock = (locked) => {
  if (!round) return;
  if (locked) {
    round.paused = false;
    ui.closeSheets();
  } else if (!document.getElementById("next") && room?.playing !== false) pause();
};
view.canvas.addEventListener("click", () => {
  sound.wake();
  if (round && !ui.sheetOpen) input.lock();
});
ui.onhover = () => sound.play("hover", { volume: 0.5 });
ui.onclick = () => {
  sound.wake();
  sound.play("click", { volume: 0.7 });
};
addEventListener("resize", () => !round && room && waiting());
// Ctrl and W together close a tab, and they sit next to each other; the driver's tab is everybody's night.
addEventListener("beforeunload", (e) => {
  if (round?.running) e.preventDefault();
});

// --- go -----------------------------------------------------------------------------------------------------
let last = performance.now();
function frame(now: number): void {
  requestAnimationFrame(frame);
  const ms = now - last;
  last = now;
  const dt = Math.min(0.05, ms / 1000);
  watch(ms);
  count(ms);
  if (round) round.frame(dt);
  else if (lobby) {
    lobby.frame(dt);
    sound.score({ menu: 0.75 });
  }
  input.clear();
}

const progress = ui.loading();
apply(settings);
Promise.all([document.fonts.load("40px Caprasimo"), loadAssets(view, progress, [sound.load()])]).then(
  ([, loaded]) => {
    assets = loaded;
    progress(1);
    menu((query.get("room") ?? "").toUpperCase().slice(0, 5));
    requestAnimationFrame(frame);
    // Checks on this computer look inside; the published page has no such door.
    if (local)
      Object.assign(window, {
        game: {
          get round() {
            return round;
          },
          get host() {
            return host;
          },
          get room() {
            return room;
          },
          view,
          sound,
          input,
          begin,
        },
      });
  },
  (error) => {
    console.error(error);
    ui.error("The game could not load. Check the connection and reload the page.");
  },
);
