import * as THREE from "three";
import type { V3 } from "../sim/types.ts";
import { shared } from "./surfaces.ts";

const MAX = 1600;

/** Sparks, dust and lost winks: one draw, moved entirely by the graphics card. */
export class Particles {
  readonly points: THREE.Points;
  private next = 0;
  private readonly geometry = new THREE.BufferGeometry();

  constructor() {
    const g = this.geometry;
    for (const [name, size] of [
      ["position", 3],
      ["velocity", 3],
      ["life", 4],
      ["tint", 4],
    ] as const)
      g.setAttribute(
        name,
        new THREE.BufferAttribute(new Float32Array(MAX * size), size).setUsage(THREE.DynamicDrawUsage),
      );
    const material = new THREE.ShaderMaterial({
      transparent: true,
      depthWrite: false,
      blending: THREE.CustomBlending,
      blendSrc: THREE.OneFactor,
      blendDst: THREE.OneMinusSrcAlphaFactor,
      uniforms: { uTime: shared.time, uHeight: { value: 800 } },
      vertexShader: /* glsl */ `
        attribute vec3 velocity; attribute vec4 life; attribute vec4 tint; // life: born, lasts, size, weight
        uniform float uTime, uHeight; varying vec4 vTint; varying float vAge;
        void main() {
          float age = uTime - life.x; vAge = age / max(life.y, 0.001); vTint = tint;
          float drag = (1.0 - exp(-age * 2.2)) / 2.2;
          vec3 at = position + velocity * drag; at.y -= life.w * age * age * 0.5;
          at += 0.05 * sin(vec3(age * 3.0 + position.x * 40.0, age * 2.3, age * 2.7 + position.z * 40.0)) * min(age, 1.0);
          vec4 mv = viewMatrix * vec4(at, 1.0);
          gl_Position = vAge < 0.0 || vAge > 1.0 ? vec4(2.0, 2.0, 2.0, 1.0) : projectionMatrix * mv;
          gl_PointSize = life.z * uHeight / max(0.1, -mv.z) * (tint.a < 0.5 ? 0.6 + vAge * 1.8 : 1.0 - vAge * 0.5);
        }`,
      fragmentShader: /* glsl */ `
        varying vec4 vTint; varying float vAge;
        void main() {
          vec2 q = gl_PointCoord - 0.5; float d = length(q);
          if (vTint.a < 0.5) { // dust: soft and grey
            float a = smoothstep(0.5, 0.1, d) * (1.0 - vAge) * 0.35; gl_FragColor = vec4(vTint.rgb * a, a);
          } else { // spark: a four-pointed twinkle
            float star = max(smoothstep(0.5, 0.0, d) * 0.5, smoothstep(0.06, 0.0, abs(q.x * q.y) * 14.0) * smoothstep(0.5, 0.05, d));
            gl_FragColor = vec4(vTint.rgb * star * (1.0 - vAge * vAge) * vTint.a, 0.0);
          }
        }`,
    });
    this.points = new THREE.Points(g, material);
    this.points.frustumCulled = false;
    this.points.renderOrder = 8;
  }

  resize(height: number): void {
    (this.points.material as THREE.ShaderMaterial).uniforms.uHeight.value = height;
  }

  burst(
    at: V3,
    o: {
      count: number;
      color: number;
      speed: number;
      life: number;
      size: number;
      weight?: number;
      bright?: number;
      up?: number;
      spread?: number;
    },
  ): void {
    const color = new THREE.Color(o.color);
    const { position, velocity, life, tint } = this.geometry.attributes as Record<
      string,
      THREE.BufferAttribute
    >;
    for (let i = 0; i < o.count; i++) {
      const k = this.next;
      this.next = (k + 1) % MAX;
      const a = Math.random() * 6.283;
      const y = Math.random() * 2 - 1;
      const r = Math.sqrt(1 - y * y);
      const s = o.speed * (0.4 + 0.6 * Math.random());
      const w = o.spread ?? 0.1;
      position.setXYZ(k, at[0] + Math.cos(a) * r * w, at[1] + y * w, at[2] + Math.sin(a) * r * w);
      velocity.setXYZ(k, Math.cos(a) * r * s, y * s + (o.up ?? 0), Math.sin(a) * r * s);
      life.setXYZW(
        k,
        shared.time.value,
        o.life * (0.6 + 0.4 * Math.random()),
        o.size * (0.6 + 0.7 * Math.random()),
        o.weight ?? 0,
      );
      tint.setXYZW(k, color.r, color.g, color.b, o.bright ?? 0);
    }
    for (const attribute of [position, velocity, life, tint]) attribute.needsUpdate = true;
  }

  /** Twinkles strung along a line. */
  line(from: V3, to: V3, color: number): void {
    const n = Math.ceil(Math.hypot(to[0] - from[0], to[1] - from[1], to[2] - from[2]) * 5);
    for (let i = 1; i <= n; i++) {
      const at = from.map((v, k) => v + ((to[k] - v) * i) / n) as V3;
      this.burst(at, { count: 2, color, speed: 0.25, life: 0.5, size: 0.05, bright: 5, spread: 0.03 });
    }
  }
}
