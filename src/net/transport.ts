import Peer, { type DataConnection } from "peerjs";

/** Carries messages between browsers. The host listens under a code; guests connect to it. */
export interface Transport {
  readonly id: string;
  open(code: string | null): Promise<void>;
  connect(code: string): Promise<string>;
  /** fast messages may be lost or arrive late: positions, not events. */
  send(to: string, message: unknown, fast: boolean): void;
  drop(peer: string): void;
  close(): void;
  onpeer: (peer: string) => void;
  onmessage: (peer: string, message: unknown) => void;
  ongone: (peer: string) => void;
  onerror: (why: string) => void;
}

const PREFIX = "dream-movers-";
const nothing = () => {};

/**
 * Browser to browser over WebRTC. The public PeerJS broker only introduces them: it sees the
 * room code and addresses, never names or anything said in the game.
 */
export class PeerTransport implements Transport {
  onpeer: Transport["onpeer"] = nothing;
  onmessage: Transport["onmessage"] = nothing;
  ongone: Transport["ongone"] = nothing;
  onerror: Transport["onerror"] = nothing;
  private peer!: Peer;
  private readonly sure = new Map<string, DataConnection>();
  private readonly fast = new Map<string, DataConnection>();

  get id(): string {
    return this.peer.id;
  }

  open(code: string | null): Promise<void> {
    return new Promise((done, fail) => {
      this.peer = code ? new Peer(PREFIX + code) : new Peer();
      this.peer.on("open", () => done());
      this.peer.on("connection", (c) => this.take(c));
      this.peer.on("disconnected", () => {
        // Losing the broker does not end the game, but nobody new can join until it is back.
        if (!this.peer.destroyed)
          setTimeout(() => !this.peer.destroyed && this.peer.disconnected && this.peer.reconnect(), 2000);
      });
      this.peer.on("error", (e) => {
        const why =
          {
            "peer-unavailable": "Nobody is waiting under that code.",
            "unavailable-id": "That code is taken. Try again.",
            network: "Cannot reach the internet.",
          }[e.type as string] ?? "The connection failed.";
        fail(new Error(why));
        if (e.type !== "network") this.onerror(why);
      });
    });
  }

  connect(code: string): Promise<string> {
    const to = PREFIX + code;
    return new Promise((done, fail) => {
      const sure = this.peer.connect(to, { label: "sure", reliable: true, serialization: "json" });
      const late = setTimeout(() => fail(new Error("Found the room, but could not connect to it.")), 15000);
      sure.on("open", () => {
        clearTimeout(late);
        this.take(this.peer.connect(to, { label: "fast", reliable: false, serialization: "json" }));
        done(to);
      });
      this.take(sure);
    });
  }

  private take(c: DataConnection): void {
    const lane = c.label === "fast" ? this.fast : this.sure;
    c.on("open", () => {
      lane.set(c.peer, c);
      if (lane === this.sure) this.onpeer(c.peer);
    });
    c.on("data", (m) => this.onmessage(c.peer, m));
    c.on("close", () => {
      if (lane.get(c.peer) !== c) return;
      lane.delete(c.peer);
      if (lane === this.sure) this.ongone(c.peer);
    });
  }

  send(to: string, message: unknown, fast: boolean): void {
    const quick = this.fast.get(to);
    if (fast && quick?.open) {
      // A full pipe means the link is slow: skip this one, a fresher one follows.
      if ((quick.dataChannel?.bufferedAmount ?? 0) < 60_000) quick.send(message);
    } else this.sure.get(to)?.send(message);
  }

  drop(peer: string): void {
    this.fast.get(peer)?.close();
    this.sure.get(peer)?.close();
    this.fast.delete(peer);
    this.sure.delete(peer);
  }

  close(): void {
    this.peer?.destroy();
  }
}

/** Tabs of one browser, for tests and for trying things alone: ?net=local */
export class LocalTransport implements Transport {
  onpeer: Transport["onpeer"] = nothing;
  onmessage: Transport["onmessage"] = nothing;
  ongone: Transport["ongone"] = nothing;
  onerror: Transport["onerror"] = nothing;
  id = "";
  private readonly air = new BroadcastChannel("dream-movers");
  private readonly known = new Set<string>();
  private joined: ((id: string) => void) | null = null;

  async open(code: string | null): Promise<void> {
    this.id = code ? PREFIX + code : `guest-${crypto.randomUUID().slice(0, 8)}`;
    this.air.onmessage = ({ data }) => {
      if (data.to !== this.id) return;
      if (data.kind === "hello" || data.kind === "welcome") {
        this.known.add(data.from);
        if (data.kind === "hello") this.air.postMessage({ kind: "welcome", from: this.id, to: data.from });
        else this.joined?.(data.from);
        this.onpeer(data.from);
      } else if (data.kind === "bye") {
        if (this.known.delete(data.from)) this.ongone(data.from);
      } else this.onmessage(data.from, data.body);
    };
    addEventListener("pagehide", () => this.close());
  }

  connect(code: string): Promise<string> {
    return new Promise((done, fail) => {
      const late = setTimeout(() => fail(new Error("Nobody is waiting under that code.")), 2500);
      this.joined = (id) => {
        clearTimeout(late);
        done(id);
      };
      this.air.postMessage({ kind: "hello", from: this.id, to: PREFIX + code });
    });
  }

  send(to: string, body: unknown): void {
    this.air.postMessage({ kind: "data", from: this.id, to, body });
  }

  drop(peer: string): void {
    this.known.delete(peer);
    this.air.postMessage({ kind: "bye", from: this.id, to: peer });
  }

  close(): void {
    for (const peer of [...this.known]) this.drop(peer);
  }
}
