import { N8AOPostPass } from "n8ao";
import {
  BloomEffect,
  ChromaticAberrationEffect,
  Effect,
  EffectComposer,
  EffectPass,
  RenderPass,
  SMAAEffect,
  SMAAPreset,
} from "postprocessing";
import * as THREE from "three";

const EXPOSURE = 3.4;
const GRAIN = 0.045;

/** Last touch on the picture: exposure, film curve, grade, grain, vignette, eyelids. */
class Finish extends Effect {
  constructor() {
    super(
      "Finish",
      /* glsl */ `
      uniform float exposure, mood, lids, hurt, grain, clock;
      vec3 film(vec3 x) { // Hable-like shoulder that keeps colour in the lamps
        x = max(vec3(0.0), x);
        return clamp((x * (2.51 * x + 0.03)) / (x * (2.43 * x + 0.59) + 0.14), 0.0, 1.0);
      }
      float speck(vec2 p) {
        uvec3 v = uvec3(p, uint(clock * 60.0)) * 1664525u + 1013904223u;
        v.x += v.y * v.z; v.y += v.z * v.x; v.z += v.x * v.y; v ^= v >> 16u; v.x += v.y * v.z;
        return float(v.x >> 8u) / 16777215.0;
      }
      void mainImage(const in vec4 inputColor, const in vec2 uv, out vec4 outputColor) {
        vec3 c = film(inputColor.rgb * exposure);
        float l = dot(c, vec3(0.2126, 0.7152, 0.0722));
        // Cool shadows and warm lights by day-dream; the nightmare drains to a sick green.
        vec3 calm = mix(vec3(0.93, 0.98, 1.13), vec3(1.05, 1.0, 0.93), smoothstep(0.0, 0.6, l));
        vec3 mare = mix(vec3(0.92, 1.0, 0.94), vec3(1.08, 0.98, 0.86), smoothstep(0.0, 0.5, l));
        c *= mix(calm, mare, mood);
        c = mix(vec3(l), c, 0.98 - 0.22 * mood);
        vec2 q = uv - 0.5;
        c *= 1.0 - smoothstep(0.32, 0.95, length(q * vec2(1.05, 1.2))) * (0.62 + 0.25 * mood);
        c = mix(c, c * vec3(1.3, 0.35, 0.3), hurt * smoothstep(0.1, 0.75, length(q)));
        c += (speck(uv * resolution) - 0.5) * grain * (0.35 + 0.65 * (1.0 - l));
        float open = (1.0 - lids) * 0.78;
        float lid = abs(q.y) + 0.25 * q.x * q.x;
        c *= 1.0 - smoothstep(open - 0.10, open, lid) * step(0.001, lids);
        outputColor = vec4(c, 1.0);
      }`,
      {
        uniforms: new Map<string, THREE.Uniform>([
          ["exposure", new THREE.Uniform(EXPOSURE)],
          ["mood", new THREE.Uniform(0)],
          ["lids", new THREE.Uniform(0)],
          ["hurt", new THREE.Uniform(0)],
          ["grain", new THREE.Uniform(GRAIN)],
          ["clock", new THREE.Uniform(0)],
        ]),
      },
    );
  }
  set(name: "exposure" | "mood" | "lids" | "hurt" | "grain" | "clock", value: number): void {
    this.uniforms.get(name)!.value = value;
  }
}

export type Quality = "low" | "medium" | "high";

export class View {
  readonly renderer: THREE.WebGLRenderer;
  readonly scene = new THREE.Scene();
  readonly camera = new THREE.PerspectiveCamera(60, 1, 0.05, 90);
  readonly finish = new Finish();
  readonly aberration = new ChromaticAberrationEffect({
    offset: new THREE.Vector2(0.0006, 0.0006),
    radialModulation: true,
    modulationOffset: 0.25,
  });
  private readonly composer: EffectComposer;
  private readonly ao: N8AOPostPass;
  private quality: Quality = "high";

  readonly canvas: HTMLCanvasElement;

  constructor(canvas: HTMLCanvasElement) {
    this.canvas = canvas;
    this.renderer = new THREE.WebGLRenderer({
      canvas,
      antialias: false,
      powerPreference: "high-performance",
      stencil: false,
      depth: false,
    });
    this.renderer.shadowMap.enabled = true;
    this.renderer.shadowMap.type = THREE.PCFShadowMap;
    this.renderer.toneMapping = THREE.NoToneMapping;
    this.renderer.info.autoReset = false;
    this.scene.fog = null;
    this.scene.background = new THREE.Color(0x000000);
    this.composer = new EffectComposer(this.renderer, { frameBufferType: THREE.HalfFloatType });
    this.composer.addPass(new RenderPass(this.scene, this.camera));
    this.ao = new N8AOPostPass(this.scene, this.camera, 1, 1);
    Object.assign(this.ao.configuration, {
      aoRadius: 0.55,
      distanceFalloff: 0.6,
      intensity: 2.6,
      halfRes: true,
      depthAwareUpsampling: true,
      gammaCorrection: false,
    });
    this.composer.addPass(this.ao);
    const bloom = new BloomEffect({
      intensity: 0.85,
      luminanceThreshold: 0.55,
      luminanceSmoothing: 0.4,
      mipmapBlur: true,
      radius: 0.78,
    });
    this.composer.addPass(new EffectPass(this.camera, bloom, this.finish));
    this.composer.addPass(new EffectPass(this.camera, new SMAAEffect({ preset: SMAAPreset.HIGH })));
    this.composer.addPass(new EffectPass(this.camera, this.aberration));
    addEventListener("resize", () => this.resize());
    this.resize();
  }

  setQuality(quality: Quality): void {
    this.quality = quality;
    this.ao.enabled = quality !== "low";
    this.ao.setQualityMode(quality === "high" ? "Medium" : "Performance");
    this.resize();
  }

  /** The player's own taste: 1 is as the film was meant to look. */
  setLook(brightness: number, grain: boolean): void {
    this.finish.set("exposure", EXPOSURE * brightness);
    this.finish.set("grain", grain ? GRAIN : 0);
  }

  resize(): void {
    const { innerWidth: w, innerHeight: h, devicePixelRatio } = window;
    const scale = { low: 0.66, medium: 0.85, high: 1 }[this.quality];
    // Sharper than 1440p buys nothing on this much film grain.
    const ratio = Math.min(devicePixelRatio * scale, Math.max(0.6, (1440 / h) * scale));
    this.renderer.setPixelRatio(ratio);
    this.composer.setSize(w, h);
    this.camera.aspect = w / h;
    this.camera.updateProjectionMatrix();
  }

  render(dt: number): void {
    this.renderer.info.reset();
    this.finish.set("clock", performance.now() % 1000);
    this.composer.render(dt);
  }
}
