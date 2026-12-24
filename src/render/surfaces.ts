import * as THREE from "three";
import { again } from "../fetch.ts";
import sizes from "./surfaces.json";

/** Light in the baked maps is divided by this; the same number as RANGE in tools/encode.py. */
export const LIGHT_RANGE = 4;

/** Everything the shaders share, so one write reaches every material. */
export const shared = {
  time: { value: 0 },
  /** How far the picture bends with distance, for when the dream slips. */
  bend: { value: new THREE.Vector2() },
  /** -1..1, the sleeper breathing under his quilt. */
  breath: { value: 0 },
};

/** The light of one room: two moods of baked maps and probes, and how far between them we are. */
export interface RoomLight {
  mood: { value: number };
  calm: { value: THREE.Data3DTexture };
  mare: { value: THREE.Data3DTexture };
  /** World to room, because rooms move and turn. */
  inverse: { value: THREE.Matrix4 };
}

interface Surface {
  map: THREE.Texture;
  normalMap: THREE.Texture;
  roughnessMap: THREE.Texture;
}

const surfaces = new Map<string, Surface>();
const RELIEF: Record<string, number> = { felt: 0.8, gum: 0.9, tiles: 0.9, boards: 0.9, velvet: 0.6 };

export async function loadSurfaces(anisotropy: number): Promise<void> {
  const loader = new THREE.TextureLoader();
  const load = async (name: string, kind: string, size: number) => {
    const texture = await again(() => loader.loadAsync(`assets/textures/${name}_${kind}.webp`));
    texture.wrapS = texture.wrapT = THREE.RepeatWrapping;
    texture.repeat.setScalar(1 / size); // model coordinates are in metres
    texture.anisotropy = anisotropy;
    texture.flipY = false;
    if (kind === "a") texture.colorSpace = THREE.SRGBColorSpace;
    return texture;
  };
  await Promise.all(
    Object.entries(sizes).map(async ([name, size]) => {
      const [map, normalMap, roughnessMap] = await Promise.all(
        ["a", "n", "r"].map((k) => load(name, k, size)),
      );
      surfaces.set(name, { map, normalMap, roughnessMap });
    }),
  );
}

export const surfaceOf = (name: string): Surface | undefined => surfaces.get(name.split("_")[0]);

const PROBE_GLSL = /* glsl */ `
uniform highp sampler3D uProbeCalm;
uniform highp sampler3D uProbeMare;
uniform mat4 uRoomInverse;
uniform float uMood;
varying vec3 vWorld;
vec3 probeFace(vec3 at, float face) {
  // 6 x 3 x 6 probes 2.4 m apart; faces lie side by side along x, so stay half a texel inside each.
  float x = clamp((at.x + 6.0) / 2.4, 0.0, 5.0) + 0.5;
  float y = at.y < 1.5 ? (at.y - 0.35) / 1.15 : 1.0 + (at.y - 1.5) / 1.9;
  vec3 uv = vec3((face * 6.0 + x) / 36.0, (clamp(y, 0.0, 2.0) + 0.5) / 3.0, (clamp((at.z + 6.0) / 2.4, 0.0, 5.0) + 0.5) / 6.0);
  return mix(texture(uProbeCalm, uv).rgb, texture(uProbeMare, uv).rgb, uMood);
}
vec3 probeLight(vec3 world, vec3 normal) {
  vec3 at = (uRoomInverse * vec4(world, 1.0)).xyz;
  vec3 n = normalize(mat3(uRoomInverse) * normal);
  vec3 w = n * n;
  return w.x * probeFace(at, n.x > 0.0 ? 0.0 : 1.0) + w.y * probeFace(at, n.y > 0.0 ? 2.0 : 3.0) +
    w.z * probeFace(at, n.z > 0.0 ? 4.0 : 5.0);
}
`;

const REFLECT_GLSL = /* glsl */ `
#if defined( USE_ENVMAP ) && defined( RE_IndirectSpecular )
  // The reflection knows nothing of corners; the baked light does.
  float seen = clamp(dot(ambient, vec3(0.333)) * 14.0 + 0.06, 0.0, 1.0);
  radiance += getIBLRadiance( geometryViewDir, geometryNormal, material.roughness ) * seen;
#endif
`;

/** Cloth has a nap that catches light at its edges, and glass is only seen where it turns away. */
const FUZZ: Record<string, number> = { felt: 0.9, weave: 0.45, velvet: 1.6 };
const EDGE_GLSL = /* glsl */ `
{
  float turned = 1.0 - saturate(dot(geometryNormal, geometryViewDir));
  outgoingLight += (reflectedLight.directDiffuse + reflectedLight.indirectDiffuse) * uFuzz * turned * turned * turned;
  diffuseColor.a = mix(diffuseColor.a, 0.85, uGlass * pow(turned, 3.5));
}
`;

const BEND_GLSL = /* glsl */ `
#include <project_vertex>
{
  vec4 bent = mvPosition;
  float far = max(0.0, -bent.z - 2.0);
  bent.xy += uBend * far * far;
  gl_Position = projectionMatrix * bent;
}
`;

export type Extra = {
  vertex?: string;
  vertexHead?: string;
  fragmentHead?: string;
  fragment?: string;
  uniforms?: Record<string, THREE.IUniform>;
};

/** Teaches a standard material the dream's light: baked maps when baked is given, else probes. */
export function patch(
  material: THREE.MeshStandardMaterial,
  light: RoomLight | null,
  baked: THREE.Texture | null,
  extra: Extra = {},
): Record<string, THREE.IUniform> {
  const uniforms: Record<string, THREE.IUniform> = {
    uProbeCalm: light?.calm ?? { value: null },
    uProbeMare: light?.mare ?? { value: null },
    uRoomInverse: light?.inverse ?? { value: new THREE.Matrix4() },
    uMood: light?.mood ?? { value: 0 },
    uMareMap: { value: baked },
    uBend: shared.bend,
    uTime: shared.time,
    uFuzz: { value: FUZZ[material.name.split("_")[0]] ?? 0 },
    uGlass: { value: material.name.startsWith("plain_glass") ? 1 : 0 },
    ...extra.uniforms,
  };
  material.onBeforeCompile = (shader) => {
    Object.assign(shader.uniforms, uniforms);
    shader.vertexShader =
      `uniform vec2 uBend;\nuniform float uTime;\nvarying vec3 vWorld;\n${extra.vertexHead ?? ""}\n${shader.vertexShader}`
        .replace("#include <begin_vertex>", `#include <begin_vertex>\n${extra.vertex ?? ""}`)
        .replace(
          "#include <project_vertex>",
          `${BEND_GLSL}\nvWorld = (modelMatrix * vec4(transformed, 1.0)).xyz;`,
        );
    const ambient = baked
      ? `vec3 ambient = mix(texture2D(lightMap, vLightMapUv).rgb, texture2D(uMareMap, vLightMapUv).rgb, uMood) * lightMapIntensity;
         // Baked light is flat, so bumps borrow their direction from the probes.
         vec3 flatN = inverseTransformDirection(nonPerturbedNormal, viewMatrix);
         vec3 bumpN = inverseTransformDirection(geometryNormal, viewMatrix);
         vec3 room = vWorld + flatN * 0.4;
         ambient *= clamp((probeLight(room, bumpN) + 0.004) / (probeLight(room, flatN) + 0.004), 0.35, 2.2);
         irradiance += ambient * PI;`
      : `vec3 ambient = probeLight(vWorld, inverseTransformDirection(geometryNormal, viewMatrix));
         #ifdef USE_COLOR
           ambient *= vColor.r;
         #endif
         irradiance += ambient * PI;`;
    shader.fragmentShader =
      `uniform float uTime, uFuzz, uGlass;\nuniform sampler2D uMareMap;\n${extra.fragmentHead ?? ""}\n${PROBE_GLSL}\n${shader.fragmentShader}`
        .replace("#include <lights_fragment_maps>", `${ambient}\n${REFLECT_GLSL}`)
        // Vertex colour holds baked shade, not paint.
        .replace("#include <color_fragment>", "")
        .replace(
          "#include <opaque_fragment>",
          `${baked ? "" : EDGE_GLSL}\n${extra.fragment ?? ""}\n#include <opaque_fragment>`,
        );
  };
  material.customProgramCacheKey = () =>
    `${baked ? "baked" : "probe"}|${extra.vertex ?? ""}|${extra.fragment ?? ""}`;
  return uniforms;
}

/** Turns an imported material, which carries only a name and a tint, into a finished one. */
export function dress(source: THREE.MeshStandardMaterial): THREE.MeshStandardMaterial {
  const surface = surfaceOf(source.name);
  const material = new THREE.MeshStandardMaterial({
    name: source.name,
    color: source.color,
    metalness: source.metalness,
    roughness: source.roughness,
  });
  if (source.name.startsWith("velvet") || source.name.startsWith("plain_glass"))
    material.side = THREE.DoubleSide;
  if (source.name.startsWith("plain_glass"))
    Object.assign(material, {
      transparent: true,
      opacity: source.name === "plain_glass" ? 0.07 : 0.3,
      depthWrite: false,
    });
  if (surface) {
    Object.assign(material, surface);
    material.roughness = source.metalness > 0.5 ? source.roughness * 2 : 1;
    material.normalScale.setScalar(RELIEF[source.name.split("_")[0]] ?? 0.7);
  }
  return material;
}

const dressed = new Map<string, THREE.MeshStandardMaterial>();

/** Lights a moving model from the room it is in; call moveTo when it changes rooms. */
export class Lit {
  room: RoomLight | null = null;
  env: THREE.Texture | null = null;
  private readonly own: THREE.Material[] = [];

  dispose(): void {
    for (const material of this.own) material.dispose();
  }

  constructor(root: THREE.Object3D, own = false, extra: Extra = {}) {
    const mine = new Map<string, THREE.MeshStandardMaterial>();
    root.traverse((node) => {
      if (!(node instanceof THREE.Mesh)) return;
      const source = node.material as THREE.MeshStandardMaterial;
      if (source.name.startsWith("glow")) return;
      const key = `${source.name}|${source.color.getHexString()}`;
      const pool = own ? mine : dressed;
      let material = pool.get(key);
      if (!material) {
        material = dress(source);
        material.vertexColors = node.geometry.hasAttribute("color");
        material.userData.uniforms = patch(material, null, null, extra);
        material.envMap = DARK;
        pool.set(key, material);
        if (own) this.own.push(material);
      }
      node.material = material;
      node.castShadow = node.receiveShadow = !source.name.startsWith("plain_glass");
      const uniforms = material.userData.uniforms as Record<string, THREE.IUniform>;
      node.onBeforeRender = () => {
        const { room } = this;
        if (!room) return;
        uniforms.uProbeCalm.value = room.calm.value;
        uniforms.uProbeMare.value = room.mare.value;
        uniforms.uRoomInverse.value = room.inverse.value;
        uniforms.uMood.value = room.mood.value;
        if (this.env) material.envMap = this.env;
        (material as unknown as { uniformsNeedUpdate: boolean }).uniformsNeedUpdate = true;
      };
    });
  }
}

/** Stands in until a room's reflection is known, so materials compile once with reflections on. */
let DARK: THREE.Texture | null = null;
export function setDarkEnv(texture: THREE.Texture): void {
  DARK = texture;
}
export const darkEnv = (): THREE.Texture | null => DARK;
