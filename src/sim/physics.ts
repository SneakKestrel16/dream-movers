import type RAPIER from "@dimforge/rapier3d-compat";
import { deadEnds, PITCH } from "./layout.ts";
import type { Placement, RoomName, RoomShape, Solid, ThingShape } from "./types.ts";

export type Rapier = typeof RAPIER;

/** Who touches whom. Membership in the high half, mask in the low, as Rapier wants it. */
const HOUSE = 1;
const MEMORY = 2;
const PLAYER = 4;
const RAY = 8;
const pack = (is: number, meets: number) => ((is << 16) | meets) >>> 0;
export const GROUPS = {
  house: pack(HOUSE, 0xffff),
  memory: pack(MEMORY, HOUSE | MEMORY | PLAYER | RAY),
  player: pack(PLAYER, HOUSE | MEMORY),
  seeHouse: pack(RAY, HOUSE),
  seeAll: pack(RAY, HOUSE | MEMORY),
};

export function colliderOf(R: Rapier, solid: Solid, scale = 1): RAPIER.ColliderDesc | null {
  const d = solid.d;
  let desc: RAPIER.ColliderDesc | null;
  if (solid.t === "b") desc = R.ColliderDesc.cuboid(d[0] * scale, d[1] * scale, d[2] * scale);
  else if (solid.t === "c") desc = R.ColliderDesc.cylinder(d[1] * scale, d[0] * scale);
  else desc = R.ColliderDesc.convexHull(new Float32Array(d.map((v) => v * scale)));
  return (
    desc
      ?.setTranslation(solid.p[0] * scale, solid.p[1] * scale, solid.p[2] * scale)
      .setRotation({ x: solid.q[0], y: solid.q[1], z: solid.q[2], w: solid.q[3] }) ?? null
  );
}

/** The still part of the world: one fixed body per room, moved whole when the dream shifts. */
export class House {
  private readonly bodies = new Map<RoomName, RAPIER.RigidBody>();
  private plugs: RAPIER.RigidBody[] = [];
  layout: Placement[] = [];

  private readonly R: Rapier;
  readonly world: RAPIER.World;
  readonly shapes: Record<RoomName, RoomShape>;

  constructor(R: Rapier, world: RAPIER.World, shapes: Record<RoomName, RoomShape>, layout: Placement[]) {
    this.R = R;
    this.world = world;
    this.shapes = shapes;
    for (const [name, shape] of Object.entries(shapes) as [RoomName, RoomShape][]) {
      const body = world.createRigidBody(R.RigidBodyDesc.fixed());
      for (const solid of shape.solids) {
        const desc = colliderOf(R, solid);
        if (desc) world.createCollider(desc.setCollisionGroups(GROUPS.house).setFriction(0.8), body);
      }
      this.bodies.set(name, body);
    }
    this.arrange(layout);
  }

  arrange(layout: Placement[]): void {
    this.layout = layout;
    for (const at of layout) {
      const body = this.bodies.get(at.room)!;
      const half = (at.turn * Math.PI) / 4;
      body.setTranslation({ x: at.x * PITCH, y: 0, z: at.z * PITCH }, false);
      body.setRotation({ x: 0, y: Math.sin(half), z: 0, w: Math.cos(half) }, false);
    }
    for (const plug of this.plugs) this.world.removeRigidBody(plug);
    this.plugs = deadEnds(layout).map(({ p, yaw }) => {
      const body = this.world.createRigidBody(
        this.R.RigidBodyDesc.fixed()
          .setTranslation(p[0], 1.5, p[2])
          .setRotation({ x: 0, y: Math.sin(yaw / 2), z: 0, w: Math.cos(yaw / 2) }),
      );
      this.world.createCollider(
        this.R.ColliderDesc.cuboid(1.25, 1.5, 0.22).setCollisionGroups(GROUPS.house),
        body,
      );
      return body;
    });
    this.world.propagateModifiedBodyPositionsToColliders();
  }
}

/** Gives a body the shape of a thing at a size, replacing any shape it had. */
export function shapeBody(
  R: Rapier,
  world: RAPIER.World,
  body: RAPIER.RigidBody,
  shape: ThingShape,
  scale: number,
  mass: number,
): void {
  while (body.numColliders() > 0) world.removeCollider(body.collider(0), false);
  const volume = shape.solids.map(({ t, d }) =>
    t === "b" ? d[0] * d[1] * d[2] * 8 : t === "c" ? Math.PI * d[0] ** 2 * d[1] * 2 : 0.1,
  );
  const total = volume.reduce((a, b) => a + b, 0);
  shape.solids.forEach((solid, i) => {
    const desc = colliderOf(R, solid, scale);
    if (!desc) return;
    desc
      .setMass((mass * volume[i]) / total)
      .setFriction(0.55)
      .setRestitution(0.12)
      .setCollisionGroups(GROUPS.memory);
    world.createCollider(desc, body);
  });
}
