import * as THREE from "three";
import { type RoomLight, shared } from "./surfaces.ts";

const NOISE = /* glsl */ `
float hash(vec3 p) { p = fract(p * vec3(443.897, 441.423, 437.195)); p += dot(p, p.yzx + 19.19); return fract((p.x + p.y) * p.z); }
float noise(vec3 p) {
  vec3 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f);
  return mix(mix(mix(hash(i), hash(i + vec3(1,0,0)), f.x), mix(hash(i + vec3(0,1,0)), hash(i + vec3(1,1,0)), f.x), f.y),
    mix(mix(hash(i + vec3(0,0,1)), hash(i + vec3(1,0,1)), f.x), mix(hash(i + vec3(0,1,1)), hash(i + vec3(1,1,1)), f.x), f.y), f.z);
}
float fbm(vec3 p) { float a = 0.5, s = 0.0; for (int i = 0; i < 5; i++) { s += a * noise(p); p = p * 2.03 + 7.1; a *= 0.5; } return s; }
`;

/** A soft shaft of dusty light, brightest where you look across it. */
export function beamMaterial(color: THREE.Color, strength = 1): THREE.ShaderMaterial {
  return new THREE.ShaderMaterial({
    transparent: true,
    depthWrite: false,
    side: THREE.DoubleSide,
    blending: THREE.AdditiveBlending,
    uniforms: { uColor: { value: color }, uStrength: { value: strength }, uTime: shared.time },
    vertexShader: /* glsl */ `
      varying vec3 vNormalV; varying vec3 vView; varying vec3 vAt; varying float vDown;
      void main() {
        vDown = 1.0 - uv.y;
        vec4 mv = modelViewMatrix * vec4(position, 1.0);
        vNormalV = normalize(normalMatrix * normal); vView = normalize(-mv.xyz);
        vAt = (modelMatrix * vec4(position, 1.0)).xyz;
        gl_Position = projectionMatrix * mv;
      }`,
    fragmentShader: /* glsl */ `
      uniform vec3 uColor; uniform float uStrength, uTime;
      varying vec3 vNormalV; varying vec3 vView; varying vec3 vAt; varying float vDown;
      ${NOISE}
      void main() {
        float edge = pow(abs(dot(normalize(vNormalV), normalize(vView))), 2.2);
        float dust = 0.55 + 0.9 * noise(vAt * 1.3 + vec3(0.0, uTime * 0.12, uTime * 0.05));
        float fade = smoothstep(0.0, 0.06, vDown) * pow(1.0 - vDown, 1.3);
        gl_FragColor = vec4(uColor * edge * dust * fade * uStrength * 0.045, 1.0);
      }`,
  });
}

/** Shallow bathwater: ripples, the room's own light on the surface, murk with depth. */
export function waterMaterial(light: RoomLight): THREE.ShaderMaterial {
  return new THREE.ShaderMaterial({
    transparent: true,
    depthWrite: false,
    uniforms: {
      uTime: shared.time,
      uMood: light.mood,
      uCalm: light.calm,
      uMare: light.mare,
      uRipples: { value: Array.from({ length: 8 }, () => new THREE.Vector4(0, 0, -99, 0)) },
    },
    vertexShader: /* glsl */ `
      varying vec3 vLocal; varying vec3 vWorldAt;
      void main() {
        vLocal = vec3(position.x, 0.32, -position.y);
        vec4 w = modelMatrix * vec4(position, 1.0); vWorldAt = w.xyz;
        gl_Position = projectionMatrix * viewMatrix * w;
      }`,
    fragmentShader: /* glsl */ `
      uniform float uTime, uMood; uniform highp sampler3D uCalm, uMare; uniform vec4 uRipples[8];
      varying vec3 vLocal; varying vec3 vWorldAt;
      ${NOISE}
      float height(vec2 p) {
        float h = noise(vec3(p * 1.7, uTime * 0.5)) * 0.6 + noise(vec3(p * 4.1 + 9.0, uTime * 0.9)) * 0.22;
        for (int i = 0; i < 8; i++) {
          float age = uTime - uRipples[i].z, d = distance(p, uRipples[i].xy);
          h += uRipples[i].w * sin((d - age * 1.6) * 14.0) * exp(-abs(d - age * 1.6) * 3.5 - age * 1.3) * step(0.0, age);
        }
        return h;
      }
      vec3 probe(vec3 at, float face) {
        vec3 uv = vec3((face * 6.0 + clamp((at.x + 6.0) / 2.4, 0.0, 5.0) + 0.5) / 36.0, 0.5, (clamp((at.z + 6.0) / 2.4, 0.0, 5.0) + 0.5) / 6.0);
        return mix(texture(uCalm, uv).rgb, texture(uMare, uv).rgb, uMood);
      }
      void main() {
        vec2 p = vLocal.xz; float e = 0.03, h = height(p);
        vec3 n = normalize(vec3(h - height(p + vec2(e, 0)), 0.42, h - height(p + vec2(0, e))));
        vec3 v = normalize(cameraPosition - vWorldAt);
        float fresnel = 0.04 + 0.96 * pow(1.0 - max(dot(n, v), 0.0), 5.0);
        vec3 r = reflect(-v, n); vec3 w = r * r;
        vec3 above = w.x * probe(vLocal, r.x > 0.0 ? 0.0 : 1.0) + w.y * probe(vLocal, 2.0) + w.z * probe(vLocal, r.z > 0.0 ? 4.0 : 5.0);
        float spark = pow(max(noise(vec3(r.xz * 9.0, 1.0)), 0.0), 9.0) * 5.0;
        vec3 deep = mix(vec3(0.10, 0.34, 0.34), vec3(0.16, 0.05, 0.05), uMood) * probe(vLocal, 2.0) * 1.0;
        float caustic = pow(1.0 - abs(noise(vec3(p * 2.6 + n.xz, uTime * 0.6)) - 0.5) * 2.0, 9.0);
        gl_FragColor = vec4(deep + probe(vLocal, 2.0) * caustic * 0.2 + above * fresnel * (2.2 + spark * 4.0), 0.55 + fresnel * 0.4);
        #include <colorspace_fragment>
      }`,
  });
}

/** Night sky round the kerb: a heavy moon, slow stars and a sea of cloud below the street. */
export function skyDome(): THREE.Mesh {
  const material = new THREE.ShaderMaterial({
    side: THREE.BackSide,
    depthWrite: false,
    uniforms: { uTime: shared.time },
    vertexShader:
      "varying vec3 vDir; void main() { vDir = position; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }",
    fragmentShader: /* glsl */ `
      uniform float uTime; varying vec3 vDir;
      ${NOISE}
      void main() {
        vec3 d = normalize(vDir);
        vec3 sky = mix(vec3(0.030, 0.050, 0.120), vec3(0.006, 0.008, 0.030), smoothstep(0.0, 0.7, d.y));
        vec3 cell = floor(d * 90.0);
        float star = step(0.9935, hash(cell)) * smoothstep(0.5, 0.0, length(fract(d * 90.0) - 0.5));
        sky += star * (0.6 + 0.6 * sin(uTime * 2.0 + hash(cell + 3.0) * 60.0)) * smoothstep(0.02, 0.3, d.y);
        vec3 m = normalize(vec3(-0.50, 0.52, 0.70)); // a crescent: one disc bites another
        float disc = smoothstep(0.985, 0.9862, dot(d, m));
        float bite = smoothstep(0.984, 0.9865, dot(d, normalize(m + vec3(0.085, 0.05, 0.02))));
        float craters = 0.75 + 0.4 * fbm(d * 22.0);
        sky = mix(sky, vec3(1.5, 1.38, 1.08) * craters, disc * (1.0 - bite));
        sky += vec3(0.20, 0.24, 0.36) * pow(max(dot(d, m), 0.0), 24.0) * 0.6;
        float depth = 1.0 / max(0.05, abs(d.y) + 0.12);
        vec3 q = vec3(d.xz * depth * 1.3, uTime * 0.02);
        float cloud = smoothstep(0.38, 0.72, fbm(q + fbm(q * 1.7)));
        float low = smoothstep(0.24, -0.10, d.y);
        vec3 lit = mix(vec3(0.05, 0.07, 0.16), vec3(0.34, 0.40, 0.58), cloud);
        sky = mix(sky, lit * (0.55 + 0.6 * max(dot(d, m), 0.0)), low * (0.35 + 0.65 * cloud));
        gl_FragColor = vec4(sky * 0.55, 1.0);
      }`,
  });
  const dome = new THREE.Mesh(new THREE.SphereGeometry(55, 48, 32), material);
  dome.renderOrder = -10;
  dome.frustumCulled = false;
  dome.name = "sky";
  return dome;
}
