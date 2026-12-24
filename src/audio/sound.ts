import { get } from "../fetch.ts";
import type { V3 } from "../sim/types.ts";
import index from "./index.json";

const PAD = 0.2; // as in tools/audio.py
type Name =
  | keyof typeof index
  | "step_wood"
  | "step_soft"
  | "step_wet"
  | "step_gum"
  | "honk"
  | "bump_wood"
  | "bump_heavy"
  | "bump_glass"
  | "bump_metal"
  | "bump_piano"
  | "bump_spring"
  | "bump_soft"
  | "lodger_step"
  | "hoy"
  | "yelp";

export interface Loop {
  volume(v: number, over?: number): void;
  move(at: V3): void;
  stop(): void;
}

/** Everything heard. Places sounds round the listener and muffles what is in another room. */
export class Sound {
  private ctx: AudioContext | null = null;
  private readonly buffers = new Map<string, AudioBuffer>();
  /** Sounds that never arrived. They stay silent; the night goes on. */
  readonly missing: string[] = [];
  /** Told of every sound, for captions. */
  heard: ((name: Name, at?: V3) => void) | null = null;
  private master!: GainNode;
  private effects!: GainNode;
  private music!: GainNode;
  private readonly songs: Partial<Record<"music_menu" | "music_calm" | "music_tense" | "music_hunt", Loop>> =
    {};
  private volumes = { master: 0.8, music: 0.7, effects: 1 };
  /** Whether a wall stands between the listener and a place. */
  walled: (at: V3) => boolean = () => false;
  private readonly recent = new Map<string, number>();

  /** Fetches and unpacks everything; playing waits for a click, as browsers insist. */
  async load(): Promise<void> {
    this.ctx = new AudioContext({ latencyHint: "interactive" });
    const { ctx } = this;
    const limit = ctx.createDynamicsCompressor();
    limit.threshold.value = -10;
    limit.ratio.value = 8;
    limit.attack.value = 0.003;
    limit.release.value = 0.2;
    const trim = ctx.createGain();
    trim.gain.value = 0.7; // the compressor adds loudness of its own
    this.master = ctx.createGain();
    this.effects = ctx.createGain();
    this.music = ctx.createGain();
    this.effects.connect(this.master);
    this.music.connect(this.master);
    this.master.connect(limit).connect(trim).connect(ctx.destination);
    this.setVolumes(this.volumes.master, this.volumes.music, this.volumes.effects);
    await Promise.all(
      Object.keys(index).map(async (name) => {
        try {
          const data = await get(`assets/audio/${name}.m4a`).then((r) => r.arrayBuffer());
          this.buffers.set(name, await ctx.decodeAudioData(data));
        } catch (error) {
          this.missing.push(name);
          console.warn("no sound", name, error);
        }
      }),
    );
  }

  wake(): void {
    if (this.ctx?.state === "suspended") void this.ctx.resume();
  }

  setVolumes(master: number, music: number, effects: number): void {
    this.volumes = { master, music, effects };
    if (!this.ctx) return;
    this.master.gain.value = master ** 1.6 * 1.3;
    this.music.gain.value = music ** 1.6;
    this.effects.gain.value = effects ** 1.6;
  }

  listen(at: V3, yaw: number, roll: boolean): void {
    if (!this.ctx) return;
    const l = this.ctx.listener;
    const [x, z] = [-Math.sin(yaw), -Math.cos(yaw)];
    if (l.positionX) {
      const now = this.ctx.currentTime + 0.03;
      for (const [param, v] of [
        [l.positionX, at[0]],
        [l.positionY, at[1]],
        [l.positionZ, at[2]],
        [l.forwardX, x],
        [l.forwardY, 0],
        [l.forwardZ, z],
        [l.upX, 0],
        [l.upY, roll ? -1 : 1],
        [l.upZ, 0],
      ] as const)
        param.linearRampToValueAtTime(v, now);
    } else {
      // Firefox still has only the old way.
      l.setPosition(...at);
      l.setOrientation(x, 0, z, 0, roll ? -1 : 1, 0);
    }
  }

  private chain(
    at: V3 | undefined,
    volume: number,
    reach: number,
  ): { input: AudioNode; gain: GainNode; pan?: PannerNode; damp?: BiquadFilterNode } | null {
    const { ctx } = this;
    if (!ctx) return null;
    const gain = ctx.createGain();
    gain.gain.value = volume;
    if (!at) {
      gain.connect(this.effects);
      return { input: gain, gain };
    }
    const pan = new PannerNode(ctx, {
      panningModel: "HRTF",
      distanceModel: "exponential",
      refDistance: reach,
      rolloffFactor: 1.5,
      positionX: at[0],
      positionY: at[1],
      positionZ: at[2],
    });
    const damp = ctx.createBiquadFilter();
    damp.type = "lowpass";
    damp.frequency.value = this.walled(at) ? 750 : 18000;
    damp.connect(gain).connect(pan).connect(this.effects);
    return { input: damp, gain, pan, damp };
  }

  play(
    name: Name,
    o: { at?: V3; volume?: number; rate?: number; reach?: number; spread?: number } = {},
  ): void {
    const { ctx } = this;
    this.heard?.(name, o.at);
    if (ctx?.state !== "running") return;
    // The same knock ten times in a frame is one knock.
    const last = this.recent.get(name) ?? -1;
    if (ctx.currentTime - last < 0.035) return;
    this.recent.set(name, ctx.currentTime);
    const buffer = this.buffers.get(name) ?? this.buffers.get(`${name}_${Math.floor(Math.random() * 3)}`);
    const chain = this.chain(o.at, o.volume ?? 1, o.reach ?? 2.5);
    if (!buffer || !chain) return;
    const source = ctx.createBufferSource();
    source.buffer = buffer;
    source.playbackRate.value = (o.rate ?? 1) * (1 + (Math.random() - 0.5) * (o.spread ?? 0.08));
    source.connect(chain.input);
    source.start();
  }

  loop(
    name: keyof typeof index,
    o: { at?: V3; volume?: number; reach?: number; bus?: "music"; from?: number } = {},
  ): Loop | null {
    const { ctx } = this;
    const buffer = this.buffers.get(name);
    if (!ctx || !buffer) return null;
    const source = ctx.createBufferSource();
    source.buffer = buffer;
    source.loop = true;
    source.loopStart = PAD;
    source.loopEnd = PAD + index[name];
    let chain: ReturnType<Sound["chain"]>;
    if (o.bus) {
      const gain = ctx.createGain();
      gain.gain.value = o.volume ?? 1;
      gain.connect(this.music);
      chain = { input: gain, gain };
    } else chain = this.chain(o.at, o.volume ?? 1, o.reach ?? 2.5);
    if (!chain) return null;
    const { input, gain, pan, damp } = chain;
    source.connect(input);
    source.start(o.from ?? 0, PAD);
    return {
      volume: (v, over = 0.12) => gain.gain.setTargetAtTime(v, ctx.currentTime, over),
      move: (at) => {
        if (!pan || !damp) return;
        pan.positionX.value = at[0];
        pan.positionY.value = at[1];
        pan.positionZ.value = at[2];
        damp.frequency.setTargetAtTime(this.walled(at) ? 750 : 18000, ctx.currentTime, 0.1);
      },
      stop: () => {
        gain.gain.setTargetAtTime(0, ctx.currentTime, 0.15);
        source.stop(ctx.currentTime + 1);
      },
    };
  }

  /** How loud each song is. They all run from the same moment, so they stay in step. */
  score(levels: { menu?: number; calm?: number; tense?: number; hunt?: number }): void {
    const { ctx } = this;
    if (ctx?.state !== "running") return;
    if (!this.songs.music_menu) {
      const from = ctx.currentTime + 0.05;
      for (const name of ["music_menu", "music_calm", "music_tense", "music_hunt"] as const)
        this.songs[name] = this.loop(name, { bus: "music", volume: 0, from }) ?? undefined;
    }
    for (const key of ["menu", "calm", "tense", "hunt"] as const)
      this.songs[`music_${key}`]?.volume(levels[key] ?? 0, key === "hunt" && levels.hunt ? 0.15 : 0.9);
  }
}
