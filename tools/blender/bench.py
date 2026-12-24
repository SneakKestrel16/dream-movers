"""The bench models.py builds puppets on: joints, physics shapes, and things sewn onto curved bodies."""

import math
from collections.abc import Callable, Sequence

import bpy
import shapes as s
from kit import Kit, yup
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

Ray = tuple[Vector, Vector]
Spread = Callable[[float, float], Ray]


class Skin:
    """The outside of some shapes, to lay pockets, stitches and lettering on."""

    def __init__(self, *objs: bpy.types.Object) -> None:
        s._refresh()
        verts: list[Vector] = []
        faces: list[list[int]] = []
        for obj in objs:
            base = len(verts)
            verts += [obj.matrix_world @ v.co for v in obj.data.vertices]
            faces += [[base + i for i in p.vertices] for p in obj.data.polygons]
        self.tree = BVHTree.FromPolygons(verts, faces)

    def at(self, ray: Ray, lift: float = 0.0) -> Vector:
        """Where a ray lands, raised by lift towards where it came from."""
        point, _, _, _ = self.tree.ray_cast(*ray)
        if point is None:  # just past an edge: wrap on to the nearest place
            on = ray[0] + ray[1] * 3
            for _ in range(4):
                point = self.tree.find_nearest(on)[0]
                on = ray[0] + ray[1] * (point - ray[0]).dot(ray[1])
            if (point - on).length > 0.06:
                raise ValueError(f"nothing under {ray}")
        return point - ray[1] * lift


def front(x: float, z: float) -> Ray:
    return Vector((x, -3, z)), Vector((0, 1, 0))


def back(x: float, z: float) -> Ray:
    return Vector((x, 3, z)), Vector((0, -1, 0))


def above(x: float, y: float) -> Ray:
    return Vector((x, y, 5)), Vector((0, 0, -1))


def round_(angle: float, z: float, x: float = 0.0, y: float = 0.0) -> Ray:
    """Inwards at height z; angle 0 is the front, positive towards +X."""
    d = Vector((-math.sin(angle), math.cos(angle), 0))
    return Vector((x, y, z)) - d * 3, d


def globe(yaw: float, up: float, at: Sequence[float]) -> Ray:
    """Inwards to a point from any side: yaw as in round_, up in radians above level."""
    d = Vector((-math.sin(yaw) * math.cos(up), math.cos(yaw) * math.cos(up), -math.sin(up)))
    return Vector(at) - d * 3, d


def panel(ray: Callable[[float, float], Ray], x: float, z: float, w: float, h: float, r: float = 0.02) -> Spread:
    """A rectangle with rounded corners, w and h in whatever units ray takes."""
    ry = min(r, h * 0.49)
    rx = min(r, w * 0.49)

    def fn(u: float, v: float) -> Ray:
        dz = (v - 0.5) * h
        over = max(0.0, abs(dz) - (h / 2 - ry)) / ry
        return ray(x + (u - 0.5) * 2 * (w / 2 - rx + rx * math.sqrt(max(0.0, 1 - over * over))), z + dz)

    return fn


def quad(ray: Callable[[float, float], Ray], a, b, c, d) -> Spread:
    """Any four corners: lower left, lower right, upper right, upper left."""

    def fn(u: float, v: float) -> Ray:
        p = [(a[i] * (1 - u) + b[i] * u) * (1 - v) + (d[i] * (1 - u) + c[i] * u) * v for i in (0, 1)]
        return ray(p[0], p[1])

    return fn


class Bench(Kit):
    """A Kit whose shapes hang on named joints instead of filling a room."""

    def __init__(self) -> None:
        super().__init__("cast", 1)
        self.root: bpy.types.Object | None = None
        self.things: dict[str, bpy.types.Object] = {}
        self.physics: dict[str, dict] = {}

    def begin(self, name: str) -> None:
        self.objs, self.solids = [], []
        self.root = s.pivot(name)
        self.things[name] = self.root

    def joint(self, name: str, at, parent=None, build=None) -> bpy.types.Object:
        """A joint at a place in the thing's own space; build's shapes are made where they belong."""
        self.settle()
        hold = s.pivot(f"{self.root.name}.{name}", at)
        s.parent(hold, parent or self.root)
        if build:
            build()
            self.hang(hold)
        return hold

    def settle(self) -> None:
        self.hang(self.root)

    def hang(self, holder: bpy.types.Object) -> None:
        # Joined first: parenting hundreds of stitches one by one takes minutes.
        if self.objs:
            s.parent(s.join(self.objs, f"{holder.name}_part"), holder)
        self.objs = []

    def end(self, **facts) -> None:
        """Files the thing, with its physics shapes unless there are none."""
        self.settle()
        name = self.root.name
        lo, hi = s.bounds([self.root])
        solids = []
        turn = Matrix(((1, 0, 0), (0, 0, 1), (0, -1, 0)))
        for solid in self.solids:
            loc, quat, _ = solid["m"].decompose()
            q = (turn @ quat.to_matrix() @ turn.transposed()).to_quaternion()
            d = solid["d"]
            if solid["t"] == "b":
                d = [d[0], d[2], d[1]]
            elif solid["t"] == "h":
                d = [c for p in d for c in yup(p)]
            solids.append({"t": solid["t"], "p": yup(loc), "q": [round(c, 5) for c in (q.x, q.y, q.z, q.w)], "d": [round(c, 4) for c in d]})
        self.physics[name] = {"size": [round(hi.x - lo.x, 3), round(hi.z - lo.z, 3), round(hi.y - lo.y, 3)], "solids": solids, **facts}

    # --- shapes ---------------------------------------------------------------------------------
    def ring(self, major, minor, at, mat, rot=(0, 0, 0)):
        """As many faces as its size deserves: a chain link needs fewer than a hat band."""
        sides = max(5, min(10, round(4 + minor * 420)))
        steps = max(9, min(40, round(8 + major * 190)))
        profile = [(major + minor * math.cos(a), minor * math.sin(a)) for a in (2 * math.pi * i / sides for i in range(sides))]
        return self.keep(s.lathe(profile, at, mat, rot, steps, closed=True))

    def blob(self, elements, mat, resolution=0.05, solid=False):
        """Metaballs come out as an even grid, however flat they are; half the faces show the same shape."""
        obj = super().blob(elements, mat, resolution, solid)
        thin = obj.modifiers.new("thin", "DECIMATE")
        thin.ratio = 0.5
        s._refresh()
        mesh = bpy.data.meshes.new_from_object(obj.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        obj.modifiers.clear()
        obj.data = mesh
        for poly in mesh.polygons:
            poly.use_smooth = True
        return obj

    def spun(self, fn, nu: int, nv: int, material, inside: bool = False) -> bpy.types.Object:
        """A surface closed in u, facing out from the middle of its rings, or in."""
        obj = self.surface(fn, nu, nv, [material])
        mesh = obj.data
        rings = []
        for j in range(nv + 1):
            ring = [mesh.vertices[j * (nu + 1) + i].co for i in range(nu)]
            rings.append(sum(ring, Vector()) / nu)
        facing = 0.0
        for n, poly in enumerate(mesh.polygons):
            j = n // nu
            facing += poly.normal.dot(poly.center - (rings[j] + rings[j + 1]) / 2) * poly.area
        if (facing < 0) != inside:
            mesh.flip_normals()
        return obj

    def threads(self, ends: Sequence[tuple[Vector, Vector]], radius: float, material) -> bpy.types.Object:
        """Many short straight threads in one mesh, square in section."""
        verts, faces = [], []
        for a, b in ends:
            along = (b - a).normalized()
            side = along.cross(Vector((0, 0, 1)) if abs(along.z) < 0.9 else Vector((1, 0, 0))).normalized() * radius
            up = along.cross(side).normalized() * radius
            base = len(verts)
            for p in (a, b):
                verts += [(p + side)[:], (p + up)[:], (p - side)[:], (p - up)[:]]
            for q in range(4):
                r = (q + 1) % 4
                faces.append((base + q, base + r, base + 4 + r, base + 4 + q))
            faces += [(base + 3, base + 2, base + 1, base), (base + 4, base + 5, base + 6, base + 7)]
        mesh = bpy.data.meshes.new("threads")
        mesh.from_pydata(verts, [], faces)
        for poly in mesh.polygons:
            poly.use_smooth = True
        return self.keep(s._link("threads", mesh, material))

    def stitch(self, points: Sequence[Vector], material, radius: float = 0.0022, dash: float = 0.012, gap: float = 0.009) -> None:
        """Running stitch along a line of points."""
        ends, at, start = [], 0.0, None
        fine = []
        for a, b in zip(points, points[1:], strict=False):
            n = max(1, int((b - a).length / 0.002))
            fine += [a.lerp(b, i / n) for i in range(n)]
        fine.append(points[-1])
        for a, b in zip(fine, fine[1:], strict=False):
            if start is None and at % (dash + gap) < dash:
                start = a
            elif start is not None and at % (dash + gap) >= dash:
                ends.append((start, a))
                start = None
            at += (b - a).length
        if ends:
            self.threads(ends, radius, material)

    def sew(self, skin: Skin, fn: Spread, cloth, thread=None, lift: float = 0.006, grain: int = 10, piping: float = 0.004) -> Skin:
        """Lays a piece of cloth on skin, with a rolled edge and stitches. Returns the cloth's own skin."""
        obj = self.surface(lambda u, v: skin.at(fn(u, v), lift), grain, grain, [cloth])
        toward = fn(0.5, 0.5)[1]
        if sum((p.normal.dot(toward) for p in obj.data.polygons), 0.0) > 0:
            obj.data.flip_normals()
        n = grain
        rim = [(i / n, 0) for i in range(n)] + [(1, i / n) for i in range(n)] + [(1 - i / n, 1) for i in range(n)] + [(0, 1 - i / n) for i in range(n + 1)]
        if piping:
            self.tube([skin.at(fn(u, v), lift * 0.6) for u, v in rim], piping, cloth, 6)
        if thread:
            self.stitch([skin.at(fn(0.5 + (u - 0.5) * 0.86, 0.5 + (v - 0.5) * 0.86), lift + 0.0012) for u, v in rim], thread)
        return Skin(obj)

    def letter(self, skin: Skin, words: str, size: float, x: float, z: float, material, lift: float = 0.003, ray=front, turn: float = 0.0) -> None:
        """Lettering that follows the body it is on."""
        obj = self.text(words, size, (0, 0, 0), material, (0, 0, 0), 0.0015)
        side = -1 if ray is back else 1
        c, n = math.cos(turn), math.sin(turn)
        for v in obj.data.vertices:
            px, pz = v.co.x * c - v.co.y * n, v.co.x * n + v.co.y * c
            v.co = skin.at(ray(x + side * px, z + pz), lift + v.co.z)
        obj.data.update()

    def path(self, skin: Skin, rays: Sequence[Ray], radius, material, lift: float = 0.0, sides: int = 6) -> bpy.types.Object:
        """A cord lying on a body."""
        return self.tube([skin.at(r, lift) for r in rays], radius, material, sides)
