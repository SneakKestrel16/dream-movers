/** Looks at rooms and models without playing. tests/shoot.mjs drives it through window.gallery. */
import * as THREE from "three";
import { MeshoptDecoder } from "three/addons/libs/meshopt_decoder.module.js";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { TEAM } from "../render/puppets.ts";
import { Room, type RoomName, tick } from "../render/rooms.ts";
import { Lit, loadSurfaces, setDarkEnv } from "../render/surfaces.ts";
import { View } from "../render/view.ts";

const view = new View(document.querySelector("canvas")!);
const loader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);
const pmrem = new THREE.PMREMGenerator(view.renderer);
setDarkEnv(pmrem.fromScene(new THREE.Scene()).texture);
const ready = loadSurfaces(8);
const rooms = new Map<string, Room>();

async function room(name: RoomName, mood: number, from: number[], to: number[], fov = 60): Promise<object> {
  await ready;
  let shown = rooms.get(name);
  if (!shown) {
    shown = await Room.load(name, loader);
    shown.reflect(view.renderer, pmrem);
    rooms.set(name, shown);
  }
  view.scene.clear();
  view.scene.add(shown.group);
  shown.place(0, 0, 0);
  shown.setMood(mood);
  view.finish.set("mood", mood);
  view.camera.position.set(from[0], from[1], from[2]);
  view.camera.lookAt(to[0], to[1], to[2]);
  view.camera.fov = fov;
  view.camera.updateProjectionMatrix();
  tick(3);
  for (let i = 0; i < 3; i++) view.render(0.016);
  const { calls, triangles } = view.renderer.info.render;
  return { calls, triangles };
}

let cast: THREE.Group | null = null;

/** Lines things up on the kerb: [name, x, z, turn in degrees, hidden parts]. */
async function things(
  list: [string, number, number, number, string[]?][],
  from: number[],
  to: number[],
  fov = 40,
): Promise<string[]> {
  await room("kerb", 0, from, to, fov);
  cast ??= (await loader.loadAsync("assets/models/cast.glb")).scene;
  const kerb = rooms.get("kerb")!;
  const names: string[] = [];
  for (const [name, x, z, turn, hidden] of list) {
    const thing = cast.getObjectByName(name)?.clone(true);
    if (!thing) throw new Error(`no ${name}: ${cast.children.map((c) => c.name)}`);
    thing.position.set(x, name === "hand" ? 0.32 : 0.03, z);
    thing.rotation.y = (turn * Math.PI) / 180;
    thing.traverse((n) => {
      if (n.name.includes(".") || n.name.includes("face")) names.push(n.name);
      if (hidden?.some((h) => n.name.endsWith(h))) n.visible = false;
    });
    const face = [0, 1, 2, 3].find((i) => !hidden?.includes(`face${i}`)) ?? 0;
    thing.traverse((n) => {
      if (n instanceof THREE.Mesh && n.material.name === "weave_team") {
        n.material = n.material.clone();
        n.material.color.setHex(TEAM[face]);
      }
    });
    const lit = new Lit(thing, true);
    lit.room = kerb.light;
    lit.env = kerb.envMap;
    view.scene.add(thing);
  }
  const lamp = new THREE.SpotLight(
    0xffe8c8,
    5 * Math.hypot(to[0] - from[0], to[2] - from[2]) ** 1.6,
    14,
    0.7,
    0.6,
  );
  lamp.position.set(from[0] + 0.6, from[1] + 0.9, from[2]);
  lamp.target.position.set(to[0], to[1], to[2]);
  lamp.castShadow = true;
  lamp.shadow.mapSize.setScalar(1024);
  view.scene.add(lamp, lamp.target);
  for (let i = 0; i < 3; i++) view.render(0.016);
  return names;
}

Object.assign(window, { gallery: { room, things } });
