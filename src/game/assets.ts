import RAPIER from "@dimforge/rapier3d-compat";
import * as THREE from "three";
import { MeshoptDecoder } from "three/addons/libs/meshopt_decoder.module.js";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { again, get } from "../fetch.ts";
import { Room } from "../render/rooms.ts";
import { loadSurfaces, setDarkEnv } from "../render/surfaces.ts";
import type { View } from "../render/view.ts";
import type { Rapier } from "../sim/physics.ts";
import { ROOM_NAMES, type RoomName, type RoomShape, type ThingShape } from "../sim/types.ts";

/** Everything fetched once and used all night. */
export interface Assets {
  R: Rapier;
  cast: THREE.Object3D;
  things: Record<string, ThingShape>;
  rooms: Record<RoomName, Room>;
  shapes: Record<RoomName, RoomShape>;
}

export async function loadAssets(
  view: View,
  progress: (part: number) => void,
  also: Promise<unknown>[],
): Promise<Assets> {
  const loader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);
  const pmrem = new THREE.PMREMGenerator(view.renderer);
  setDarkEnv(pmrem.fromScene(new THREE.Scene()).texture);
  let done = 0;
  const total = ROOM_NAMES.length + 4 + also.length;
  const step = <T>(p: Promise<T>): Promise<T> => p.finally(() => progress((++done / total) * 0.95));
  // Materials are made as rooms arrive, so their pictures have to be there first.
  const surfaces = step(loadSurfaces(Math.min(8, view.renderer.capabilities.getMaxAnisotropy())));
  const [, cast, things, , ...list] = await Promise.all([
    surfaces,
    step(again(() => loader.loadAsync("assets/models/cast.glb"))),
    step(get("assets/models/cast.json").then((r) => r.json() as Promise<Record<string, ThingShape>>)),
    step(RAPIER.init()),
    ...ROOM_NAMES.map((name) => step(surfaces.then(() => Room.load(name, loader)))),
  ]);
  await Promise.all(also.map(step));
  for (const room of list) room.reflect(view.renderer, pmrem);
  const rooms = Object.fromEntries(list.map((r) => [r.name, r])) as Record<RoomName, Room>;
  const shapes = Object.fromEntries(list.map((r) => [r.name, r.info])) as unknown as Record<
    RoomName,
    RoomShape
  >;
  return { R: RAPIER, cast: cast.scene, things, rooms, shapes };
}
