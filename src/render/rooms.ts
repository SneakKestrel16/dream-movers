import * as THREE from "three";
import type { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { again, get } from "../fetch.ts";
import { ROOM_NAMES, type RoomName, type RoomShape } from "../sim/types.ts";
import { beamMaterial, skyDome, waterMaterial } from "./effects.ts";
import { darkEnv, dress, type Extra, LIGHT_RANGE, Lit, patch, type RoomLight, shared } from "./surfaces.ts";

export { ROOM_NAMES, type RoomName };

export interface RoomInfo extends RoomShape {
  beams: {
    moods: string;
    from: [number, number, number];
    to: [number, number, number];
    color: [number, number, number];
    spread: number;
    width: number;
  }[];
  glows: Record<string, { color: [number, number, number]; calm: number; mare: number }>;
  probes: { calm: number[]; mare: number[] };
}

/** The quilt rises and falls over him. */
const BREATHING: Extra = {
  uniforms: { uBreath: shared.breath },
  vertexHead: "uniform float uBreath;",
  vertex:
    "transformed.y += 0.085 * uBreath * exp(-position.x * position.x / 2.2) * smoothstep(1.45, 1.75, position.y);",
};

/** Baked probes as a small 3D picture: 6 faces side by side in x, 3 heights, 6 deep. */
function probeTexture(values: number[]): THREE.Data3DTexture {
  const data = new Uint16Array(36 * 3 * 6 * 4);
  for (let h = 0; h < 3; h++)
    for (let row = 0; row < 6; row++)
      for (let x = 0; x < 6; x++)
        for (let face = 0; face < 6; face++) {
          const from = (((h * 6 + row) * 6 + x) * 6 + face) * 3;
          const z = 5 - row; // Blender's y runs against the game's z
          const to = ((z * 3 + h) * 36 + face * 6 + x) * 4;
          for (let c = 0; c < 3; c++) data[to + c] = THREE.DataUtils.toHalfFloat(values[from + c]);
          data[to + 3] = THREE.DataUtils.toHalfFloat(1);
        }
  const texture = new THREE.Data3DTexture(data, 36, 3, 6);
  texture.type = THREE.HalfFloatType;
  texture.format = THREE.RGBAFormat;
  texture.minFilter = texture.magFilter = THREE.LinearFilter;
  texture.needsUpdate = true;
  return texture;
}

export class Room {
  readonly group = new THREE.Group();
  readonly light: RoomLight;
  readonly moving = new Map<string, THREE.Object3D>();
  readonly lit: Lit[] = [];
  water: THREE.ShaderMaterial | null = null;
  private readonly baked: THREE.MeshStandardMaterial[] = [];
  private readonly glows: {
    material: THREE.MeshBasicMaterial;
    color: THREE.Color;
    calm: number;
    mare: number;
  }[] = [];
  private readonly beams: { material: THREE.ShaderMaterial; moods: string }[] = [];
  private env: { calm: THREE.Texture; mare: THREE.Texture } | null = null;

  readonly name: RoomName;
  readonly info: RoomInfo;

  private constructor(
    name: RoomName,
    info: RoomInfo,
    scene: THREE.Group,
    calm: THREE.Texture,
    mare: THREE.Texture,
  ) {
    this.name = name;
    this.info = info;
    this.group.name = name;
    this.light = {
      mood: { value: 0 },
      calm: { value: probeTexture(info.probes.calm) },
      mare: { value: probeTexture(info.probes.mare) },
      inverse: { value: new THREE.Matrix4() },
    };
    const glow = new Map<string, THREE.MeshBasicMaterial>();
    for (const [key, { color, calm: a, mare: b }] of Object.entries(info.glows)) {
      const material = new THREE.MeshBasicMaterial({ name: key });
      glow.set(key, material);
      const tint = new THREE.Color().setRGB(color[0], color[1], color[2], THREE.SRGBColorSpace);
      this.glows.push({ material, color: tint, calm: a, mare: b });
    }
    const done = new Map<string, THREE.Material>();
    const still: THREE.Mesh[] = [];
    scene.traverse((node) => {
      if (node.name.startsWith("dyn_")) this.moving.set(node.name.slice(4), node);
      if (!(node instanceof THREE.Mesh)) return;
      const source = node.material as THREE.MeshStandardMaterial;
      if (glow.has(source.name)) node.material = glow.get(source.name)!;
      else if (node.geometry.hasAttribute("uv1")) still.push(node);
    });
    for (const node of still) {
      const source = node.material as THREE.MeshStandardMaterial;
      let material = done.get(source.name) as THREE.MeshStandardMaterial | undefined;
      if (!material) {
        material = dress(source);
        material.lightMap = calm;
        material.lightMapIntensity = LIGHT_RANGE;
        material.envMap = darkEnv();
        patch(
          material,
          this.light,
          mare,
          name === "sleeper" && source.name.startsWith("weave_quilt") ? BREATHING : {},
        );
        done.set(source.name, material);
        this.baked.push(material);
      }
      node.material = material;
      node.receiveShadow = node.castShadow = true;
    }
    for (const node of this.moving.values()) {
      const lit = new Lit(node, true);
      lit.room = this.light;
      this.lit.push(lit);
    }
    this.group.add(scene);
    for (const beam of info.beams) {
      const from = new THREE.Vector3(...beam.from);
      const to = new THREE.Vector3(...beam.to);
      const length = from.distanceTo(to);
      const material = beamMaterial(new THREE.Color(...beam.color));
      const end = beam.width + beam.spread * length;
      const cone = new THREE.Mesh(new THREE.CylinderGeometry(beam.width, end, length, 40, 1, true), material);
      cone.position.lerpVectors(from, to, 0.5);
      cone.quaternion.setFromUnitVectors(new THREE.Vector3(0, -1, 0), to.sub(from).normalize());
      cone.renderOrder = 5;
      this.group.add(cone);
      this.beams.push({ material, moods: beam.moods });
    }
    if (info.marks.water) {
      this.water = waterMaterial(this.light);
      const water = new THREE.Mesh(new THREE.PlaneGeometry(14, 14), this.water);
      water.rotation.x = -Math.PI / 2;
      water.position.y = info.marks.water[1];
      water.renderOrder = 2;
      this.group.add(water);
    }
    if (name === "kerb") this.group.add(skyDome());
    this.setMood(0);
  }

  static async load(name: RoomName, loader: GLTFLoader): Promise<Room> {
    const picture = async (mood: string) => {
      const texture = await again(() =>
        new THREE.TextureLoader().loadAsync(`assets/rooms/${name}_${mood}.webp`),
      );
      texture.colorSpace = THREE.SRGBColorSpace;
      texture.flipY = false;
      texture.channel = 1;
      texture.generateMipmaps = false; // its islands would bleed into each other
      texture.minFilter = THREE.LinearFilter;
      return texture;
    };
    const [gltf, info, calm, mare] = await Promise.all([
      again(() => loader.loadAsync(`assets/rooms/${name}.glb`)),
      get(`assets/rooms/${name}.json`).then((r) => r.json() as Promise<RoomInfo>),
      picture("calm"),
      picture("mare"),
    ]);
    return new Room(name, info, gltf.scene, calm, mare);
  }

  /** Photographs the room from its middle in both moods, for reflections. */
  reflect(renderer: THREE.WebGLRenderer, pmrem: THREE.PMREMGenerator): void {
    const target = new THREE.WebGLCubeRenderTarget(128, { type: THREE.HalfFloatType });
    const camera = new THREE.CubeCamera(0.1, 60, target);
    const scene = new THREE.Scene();
    const { parent } = this.group;
    const { position, rotation } = this.group;
    const [at, turn] = [position.clone(), rotation.y];
    scene.add(this.group, camera);
    this.place(0, 0, 0);
    camera.position.set(1.6, 1.9, 1.6);
    const shot = (mood: number) => {
      this.setMood(mood);
      camera.update(renderer, scene);
      return pmrem.fromCubemap(target.texture).texture;
    };
    this.env = { calm: shot(0), mare: shot(1) };
    target.dispose();
    this.place(at.x, at.z, turn);
    parent?.add(this.group);
    this.setMood(0);
  }

  get envMap(): THREE.Texture | null {
    return this.env ? (this.light.mood.value > 0.5 ? this.env.mare : this.env.calm) : null;
  }

  place(x: number, z: number, turn: number): void {
    this.group.position.set(x, 0, z);
    this.group.rotation.y = turn;
    this.group.updateMatrixWorld(true);
    this.light.inverse.value.copy(this.group.matrixWorld).invert();
  }

  /** 0 is a quiet night, 1 a nightmare. flicker dims lamps without touching the baked light. */
  setMood(mood: number, flicker = 1): void {
    this.light.mood.value = mood;
    for (const { material, color, calm, mare } of this.glows)
      material.color.copy(color).multiplyScalar((calm + (mare - calm) * mood) * flicker);
    for (const { material, moods } of this.beams)
      material.uniforms.uStrength.value = moods === "both" ? 1 : moods === "calm" ? 1 - mood : mood;
    const env = this.envMap;
    if (env) {
      for (const material of this.baked) material.envMap = env;
      for (const lit of this.lit) lit.env = env;
    }
  }

  mark(name: string, target = new THREE.Vector3()): THREE.Vector3 {
    const at = this.info.marks[name];
    if (!at) throw new Error(`${this.name} has no mark ${name}`);
    return target.set(...at).applyMatrix4(this.group.matrixWorld);
  }
}

export const tick = (time: number): void => {
  shared.time.value = time;
};
