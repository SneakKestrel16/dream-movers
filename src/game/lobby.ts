import * as THREE from "three";
import type { Member } from "../net/room.ts";
import { Lights } from "../render/lights.ts";
import { Lodger, Mover } from "../render/puppets.ts";
import { tick } from "../render/rooms.ts";
import type { View } from "../render/view.ts";
import type { PlayerView, V3 } from "../sim/types.ts";
import type { Assets } from "./assets.ts";

const SPOTS: V3[] = [
  [0.35, 0.03, 0.2],
  [1.3, 0.03, -0.1],
  [2.25, 0.03, -0.05],
  [3.15, 0.03, 0.35],
];

/** The kerb at night, behind the menu: an empty street, or your crew lined up by the van. */
export class Lobby {
  private readonly group = new THREE.Group();
  private readonly movers = new Map<string, { mover: Mover; face: number; name: string }>();
  private readonly lights: Lights;
  private readonly lodger: Lodger;
  private time = 0;
  private crowd = 0;
  private crew: Member[] = [];
  private readonly view: View;
  private readonly assets: Assets;

  constructor(view: View, assets: Assets) {
    this.view = view;
    this.assets = assets;
    view.scene.clear();
    view.scene.add(this.group);
    this.lights = new Lights(this.group, false);
    this.lodger = new Lodger(assets.cast); // never seen here, but its lamp is one of the fixed set
    this.group.add(this.lodger.root, assets.rooms.kerb.group);
    assets.rooms.kerb.group.visible = true;
    assets.rooms.kerb.place(0, 0, 0);
    assets.rooms.kerb.setMood(0);
  }

  show(crew: Member[]): void {
    this.crew = crew;
    for (const [id, { mover }] of [...this.movers]) {
      const m = crew.find((q) => q.id === id);
      const old = this.movers.get(id)!;
      if (m && m.face === old.face && m.name === old.name) continue;
      this.group.remove(mover.root);
      this.movers.delete(id);
    }
    for (const m of crew) {
      if (this.movers.has(m.id)) continue;
      const mover = new Mover(this.assets.cast, m.face, m.name);
      mover.wave(this.time + 1.8);
      this.movers.set(m.id, { mover, face: m.face, name: m.name });
      this.group.add(mover.root);
    }
  }

  /** Where on the page the ground under someone's feet is. */
  at = (i: number): { x: number; y: number } => {
    const camera = this.view.camera.clone();
    this.aim(camera, 1);
    camera.updateMatrixWorld();
    const p = new THREE.Vector3(...SPOTS[i]).setY(-0.02).project(camera);
    return { x: ((p.x + 1) / 2) * innerWidth, y: ((1 - p.y) / 2) * innerHeight };
  };

  private aim(camera: THREE.PerspectiveCamera, crowd: number): void {
    const sway = this.time * 0.13;
    const alone = [
      new THREE.Vector3(3.6 + Math.sin(sway) * 0.25, 1.55 + Math.sin(sway * 1.7) * 0.08, 5.6),
      new THREE.Vector3(-0.9, 2.05, -1.6),
    ];
    const together = [new THREE.Vector3(1.85, 0.98, 4.5), new THREE.Vector3(1.72, 0.78, 0)];
    camera.position.lerpVectors(alone[0], together[0], crowd);
    camera.lookAt(alone[1].lerp(together[1], crowd));
    camera.fov = 52 - crowd * 6;
    camera.updateProjectionMatrix();
  }

  frame(dt: number): void {
    this.time += dt;
    tick(this.time);
    const { view, assets } = this;
    this.crowd += ((this.crew.length ? 1 : 0) - this.crowd) * (1 - Math.exp(-dt * 4));
    this.aim(view.camera, this.crowd);
    this.lodger.update(
      { p: [0, 0, 0], yaw: 0, mode: "away", speed: 0, s: 1, float: 0, victim: null },
      dt,
      this.time,
    );
    this.crew.forEach((m, i) => {
      const { mover } = this.movers.get(m.id)!;
      const look = Math.sin(this.time * 0.5 + i * 2) * 0.12;
      const v: PlayerView = {
        id: m.id,
        p: SPOTS[i],
        yaw: Math.PI + (1.72 - SPOTS[i][0]) * -0.14 + look,
        pitch: 0.03,
        pace: 0,
        crouch: false,
        air: false,
        lamp: true,
        state: "ok",
        tool: -1,
        hold: -1,
        tiny: false,
        wrong: [],
        using: false,
        sorry: false,
      };
      mover.update(v, dt, this.time, this.lodger, new THREE.Vector3(0, 99, 0));
      mover.lit.room = assets.rooms.kerb.light;
      mover.lit.env = assets.rooms.kerb.envMap;
    });
    // A key light on whoever is there, as at a school photograph.
    this.lights.shine(0, this.crowd * 46, new THREE.Vector3(3.6, 2.7, 4.6), new THREE.Vector3(1.6, 0.5, 0));
    for (let i = 1; i < 4; i++) this.lights.shine(i, 0, view.camera.position, view.camera.position);
    this.lights.update(dt);
    view.render(dt);
  }

  stop(): void {
    this.lights.dispose();
    this.lodger.light.dispose();
    for (const { mover } of this.movers.values()) mover.tag.material.map?.dispose();
    this.view.scene.clear();
  }
}
