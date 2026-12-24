"""Builds one room of the dream: its shell, furniture, physics shapes, lights and light bake.

A room is a 16 m square cell with 1 m walls and a doorway in the middle of every side, so rooms
can trade places while the dreamer stirs. Each is lit twice, "calm" and "mare" (nightmare), and
the game fades between the two.

Everything goes through Kit, which writes, per room:
  <name>.glb          the still scenery in one mesh, plus "dyn_" nodes the game moves
  <name>.json         physics shapes, spawn points, lamps, glows and light probes
  build/bake/*.npy    raw light, turned into webp by tools/encode.py
"""

import json
import math
import random
from collections.abc import Callable, Sequence

import bpy
import numpy as np
import shapes as s
from mathutils import Matrix, Vector, noise

ROOMS = s.ROOT / "public" / "assets" / "rooms"
RAW = s.ROOT / "build" / "bake"
HALF = 7.0  # inner half width
WALL = 1.0
DOOR_W, DOOR_H = 2.4, 3.0
MOODS = ("calm", "mare")
PROBES = [-6.0, -3.6, -1.2, 1.2, 3.6, 6.0]
PROBE_HEIGHTS = [0.35, 1.5, 3.4]

Vec = Sequence[float]


def yup(v: Vec) -> list[float]:
    """Blender's Z-up point as the game's Y-up one."""
    return [round(v[0], 4), round(v[2], 4), round(-v[1], 4)]


class Kit:
    def __init__(self, name: str, height: float) -> None:
        s.reset()
        for light in list(bpy.data.lights):
            bpy.data.lights.remove(light)
        self.name, self.h = name, height
        self.objs: list[bpy.types.Object] = []
        self.dyn: list[bpy.types.Object] = []
        self.solids: list[dict] = []
        self.lights: dict[str, list[bpy.types.Object]] = {m: [] for m in MOODS}
        self.glows: dict[str, tuple[Vec, float, float]] = {}
        self.spawns: list[dict] = []
        self.marks: dict[str, list[float]] = {}
        self.beams: list[dict] = []
        self.rand = random.Random(name)

    # --- shapes. solid=True also gives the shape a physics twin -------------------------------
    def keep(self, obj: bpy.types.Object) -> bpy.types.Object:
        self.objs.append(obj)
        return obj

    def box(self, size: Vec, at: Vec, mat, rot: Vec = (0, 0, 0), bevel=0.02, solid=False):
        obj = self.keep(s.box(size, at, mat, bevel, rot))
        if solid:
            self.block(size, at, rot)
        return obj

    def cyl(self, r0, r1, height, at: Vec, mat, rot: Vec = (0, 0, 0), solid=False, segments=28):
        obj = self.keep(s.cyl(r0, r1, height, at, mat, rot, segments))
        if solid:
            self._solid("c", at, rot, [max(r0, r1), height / 2])
        return obj

    def ball(self, r, at: Vec, mat, scale: Vec = (1, 1, 1), rot: Vec = (0, 0, 0), solid=False, segments=28):
        obj = self.keep(s.sphere(r, at, mat, scale, rot, segments))
        if solid:
            self.hull(obj)
        return obj

    def lathe(self, profile, at: Vec, mat, rot: Vec = (0, 0, 0), segments=32):
        return self.keep(s.lathe(profile, at, mat, rot, segments))

    def tube(self, points, radius, mat, sides=10):
        return self.keep(s.tube(points, radius, mat, sides))

    def ring(self, major, minor, at: Vec, mat, rot: Vec = (0, 0, 0)):
        return self.keep(s.torus(major, minor, at, mat, rot))

    def blob(self, elements, mat, resolution=0.05, solid=False):
        obj = self.keep(s.blob(elements, mat, resolution))
        if solid:
            self.hull(obj)
        return obj

    def text(self, words: str, size: float, at: Vec, mat, rot: Vec = (1.5708, 0, 0), depth=0.004, wobble=0.0):
        curve = bpy.data.curves.new("text", "FONT")
        curve.body, curve.size, curve.extrude = words, size, depth
        curve.align_x, curve.align_y = "CENTER", "CENTER"
        curve.resolution_u = 3
        holder = bpy.data.objects.new("text", curve)
        bpy.context.scene.collection.objects.link(holder)
        mesh = bpy.data.meshes.new_from_object(holder.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        bpy.data.objects.remove(holder)
        for v in mesh.vertices:
            v.co.y += wobble * math.sin(v.co.x * 5.1) + wobble * 0.6 * math.sin(v.co.x * 13)
        obj = s._link("text", mesh, None)
        mesh.materials.clear()
        mesh.materials.append(mat)
        return self.keep(s._place(obj, at, rot))

    def surface(self, fn, nu: int, nv: int, mats: list, pick=None, smooth=True, flip=False) -> bpy.types.Object:
        """A sheet through fn(u, v) for u, v in 0..1; pick(i, j) chooses each face's material."""
        verts = [tuple(fn(i / nu, j / nv)) for j in range(nv + 1) for i in range(nu + 1)]
        w = nu + 1
        faces = [(j * w + i, j * w + i + 1, (j + 1) * w + i + 1, (j + 1) * w + i) for j in range(nv) for i in range(nu)]
        if flip:
            faces = [f[::-1] for f in faces]
        mesh = bpy.data.meshes.new("surface")
        mesh.from_pydata(verts, [], faces)
        for m in mats:
            mesh.materials.append(m)
        for n, poly in enumerate(mesh.polygons):
            poly.use_smooth = smooth
            if pick:
                poly.material_index = pick(n % nu, n // nu)
        mesh.update()
        return self.keep(s._link("surface", mesh, None))

    # --- physics --------------------------------------------------------------------------------
    def block(self, size: Vec, at: Vec, rot: Vec = (0, 0, 0)) -> None:
        self._solid("b", at, rot, [d / 2 for d in size])

    def _solid(self, kind: str, at: Vec, rot: Vec, dims: list) -> None:
        m = Matrix.Translation(Vector(at)) @ (
            Matrix.Rotation(rot[2], 4, "Z") @ Matrix.Rotation(rot[1], 4, "Y") @ Matrix.Rotation(rot[0], 4, "X")
        )
        self.solids.append({"t": kind, "m": m, "d": dims})

    def hull(self, obj: bpy.types.Object) -> None:
        """A convex wrap of obj, thinned to a handful of points in even directions."""
        co = np.array([v.co[:] for v in obj.data.vertices])
        golden = math.pi * (3 - math.sqrt(5))
        picks = set()
        for i in range(40):
            z = 1 - 2 * (i + 0.5) / 40
            r = math.sqrt(1 - z * z)
            d = np.array([r * math.cos(golden * i), r * math.sin(golden * i), z])
            picks.add(int(np.argmax(co @ d)))
        s._refresh()
        self.solids.append({"t": "h", "m": obj.matrix_world.copy(), "d": [co[i].tolist() for i in picks]})

    # --- placing whole pieces of furniture ------------------------------------------------------
    def put(self, build: Callable[[], None], at: Vec, turn: float = 0.0, scale: float = 1.0, rot: Vec | None = None) -> None:
        """Runs build round the origin, then moves everything it made (degrees)."""
        o, c, p = len(self.objs), len(self.solids), len(self.spawns)
        build()
        s._refresh()
        r = Matrix.Rotation(math.radians(turn), 4, "Z")
        if rot is not None:
            r = r @ Matrix.Rotation(math.radians(rot[0]), 4, "X") @ Matrix.Rotation(math.radians(rot[1]), 4, "Y")
        m = Matrix.Translation(Vector(at)) @ r @ Matrix.Scale(scale, 4)
        for obj in self.objs[o:]:
            obj.matrix_world = m @ obj.matrix_world
        for solid in self.solids[c:]:
            solid["m"] = m @ solid["m"]
        for spawn in self.spawns[p:]:
            spawn["at"] = (m @ Vector(spawn["at"]))[:]
        s._refresh()

    # --- light ----------------------------------------------------------------------------------
    def glow(self, name: str, color: Vec, calm: float, mare: float):
        """A shining material whose strength follows the mood."""
        self.glows[f"glow_{name}"] = (color, calm, mare)
        return s.mat(f"glow_{name}", color, emission=max(calm, 0.001))

    def lamp(self, moods: str, at: Vec, color: Vec, watts: float, size: float = 0.15) -> None:
        self._light("POINT", moods, at, color, watts, lambda d: setattr(d, "shadow_soft_size", size))

    def area(self, moods: str, at: Vec, aim: Vec, color: Vec, watts: float, size: Vec) -> None:
        def shape(d) -> None:
            d.shape, d.size, d.size_y = "RECTANGLE", size[0], size[1]

        self._light("AREA", moods, at, color, watts, shape, aim)

    def spot(self, moods: str, at: Vec, aim: Vec, color: Vec, watts: float, degrees: float, size=0.1, beam=True) -> None:
        def shape(d) -> None:
            d.spot_size, d.spot_blend, d.shadow_soft_size = math.radians(degrees), 0.35, size

        self._light("SPOT", moods, at, color, watts, shape, aim)
        if beam:
            self.beam(moods, at, aim, color, math.tan(math.radians(degrees / 2)))

    def beam(self, moods: str, at: Vec, aim: Vec, color: Vec, spread: float, width: float = 0.12) -> None:
        """A visible shaft of light, drawn by the game."""
        self.beams.append({"moods": moods, "from": yup(at), "to": yup(aim), "color": list(color), "spread": round(spread, 3), "width": width})

    def _light(self, kind, moods, at, color, watts, shape, aim=None) -> None:
        data = bpy.data.lights.new("light", kind)
        # Used as they are, not converted: linear values made every lamp look like neon.
        data.color, data.energy = color, watts
        shape(data)
        obj = bpy.data.objects.new("light", data)
        bpy.context.scene.collection.objects.link(obj)
        obj.location = Vector(at)
        if aim is not None:
            obj.rotation_euler = (Vector(aim) - Vector(at)).to_track_quat("-Z", "Y").to_euler()
        for mood in MOODS:
            if mood in moods or moods == "both":
                self.lights[mood].append(obj)

    # --- places ---------------------------------------------------------------------------------
    def spawn(self, at: Vec, size: str = "small") -> None:
        """Where a memory may appear: size is the largest that fits, small, medium or large."""
        self.spawns.append({"at": tuple(at), "size": size})

    def mark(self, name: str, at: Vec) -> None:
        self.marks[name] = yup(at)

    def moving(self, name: str, parts: Sequence[bpy.types.Object], at: Vec = (0, 0, 0)) -> bpy.types.Object:
        """Takes parts out of the still scenery and hangs them on a node the game can move."""
        hold = s.pivot(f"dyn_{name}", at)
        for part in parts:
            if part in self.objs:
                self.objs.remove(part)
            s.parent(part, hold)
        self.dyn.append(hold)
        return hold

    # --- the shell ------------------------------------------------------------------------------
    def shell(self, wall, floor, ceiling, trim, skirting: float = 0.32, lower=None, rail: float = 0.0) -> None:
        """Walls with four doorways, floor, ceiling and mouldings. lower is panelling up to rail."""
        h, out = self.h, HALF + WALL
        self.box((out * 2, out * 2, 0.5), (0, 0, -0.25), floor, bevel=0, solid=True)
        self.box((HALF * 2 + 0.1, HALF * 2 + 0.1, 0.2), (0, 0, h + 0.1), ceiling, bevel=0, solid=True)
        side = (out * 2 - DOOR_W) / 2
        for k in range(4):
            turn = k * math.pi / 2

            def at(x: float, y: float, z: float, turn=turn) -> tuple[float, float, float]:
                c, n = math.cos(turn), math.sin(turn)
                return (x * c - y * n, x * n + y * c, z)

            rot, mid = (0, 0, turn), HALF + WALL / 2
            for m in (-1, 1):
                x = m * (DOOR_W + side) / 2
                self.box((side, WALL, h), at(x, mid, h / 2), wall, rot, 0, True)
                span = HALF - DOOR_W / 2 - 0.16
                xs = m * (HALF - span / 2)
                self.box((span, 0.07, skirting), at(xs, HALF - 0.03, skirting / 2), trim, rot)
                self.box((span, 0.11, 0.05), at(xs, HALF - 0.04, skirting), trim, rot)
                if lower is not None:
                    self.box((span, 0.04, rail), at(xs, HALF - 0.015, rail / 2), lower, rot, 0)
                    self.box((span, 0.10, 0.09), at(xs, HALF - 0.04, rail), trim, rot)
                # Door casing, a little crooked like everything on a puppet set.
                lean = (0, m * 0.018, turn)
                self.box((0.24, 0.16, DOOR_H + 0.1), at(m * (DOOR_W / 2 + 0.06), HALF - 0.03, DOOR_H / 2), trim, lean, 0.03)
                self.box((0.32, 0.20, 0.34), at(m * (DOOR_W / 2 + 0.06), HALF - 0.04, 0.17), trim, rot, 0.03)
            self.box((DOOR_W, WALL, h - DOOR_H), at(0, mid, (h + DOOR_H) / 2), wall, rot, 0, True)
            self.box((DOOR_W + 0.6, 0.2, 0.28), at(0, HALF - 0.05, DOOR_H + 0.12), trim, rot, 0.04)
            self.box((DOOR_W + 0.8, 0.28, 0.08), at(0, HALF - 0.08, DOOR_H + 0.29), trim, rot, 0.02)
            self.box((HALF * 2, 0.16, 0.16), at(0, HALF - 0.06, h - 0.08), trim, rot, 0.05)
            self.box((HALF * 2, 0.09, 0.30), at(0, HALF - 0.03, h - 0.28), trim, rot, 0.03)

    # --- finishing ------------------------------------------------------------------------------
    def finish(self, texels: int = 2048, samples: int = 384, wonk: float = 0.035, preview: bool = False) -> None:
        s._refresh()
        room = s.join(self.objs, "room")
        self._tidy(room, wonk)
        s.box_uv(room)
        for hold in self.dyn:
            for obj in [hold, *hold.children_recursive]:
                if obj.type == "MESH":
                    s.box_uv(obj)
        self._unwrap(room, texels)
        self._write_json()
        self._bake(room, texels, samples)
        room.data.uv_layers["UVMap"].active_render = True
        s.export(ROOMS / f"{self.name}.glb", [room, *self.dyn])
        print(f"[room] {self.name}: {len(room.data.polygons)} faces, {len(self.solids)} solids")

    def _tidy(self, room: bpy.types.Object, wonk: float) -> None:
        """Drops faces nobody can see and bends straight lines slightly, as if built by hand."""
        import bmesh

        bm = bmesh.new()
        bm.from_mesh(room.data)
        bm.transform(room.matrix_world)
        room.matrix_world = Matrix.Identity(4)
        out = HALF + WALL - 0.01
        dead = []
        for f in bm.faces:
            c = f.calc_center_median()
            if abs(c.x) > out or abs(c.y) > out or c.z < -0.01 or c.z > self.h + 0.02 or (c.z < 0.004 and f.normal.z < -0.9):
                dead.append(f)
        bmesh.ops.delete(bm, geom=dead, context="FACES")
        for v in bm.verts:
            p = v.co
            edge = max(abs(p.x), abs(p.y))
            fade = min(1.0, max(0.0, (HALF - edge + 0.35) / 0.6)) * min(1.0, p.z / 0.5)
            if fade > 0:
                n = noise.noise_vector(p * 0.55)
                v.co += Vector((n.x, n.y, n.z * 0.6)) * wonk * 2.0 * fade
        bm.to_mesh(room.data)
        bm.free()

    def _unwrap(self, room: bpy.types.Object, texels: int) -> None:
        mesh = room.data
        light = mesh.uv_layers.new(name="Light")
        mesh.uv_layers.active = light
        bpy.ops.object.select_all(action="DESELECT")
        room.select_set(True)
        bpy.context.view_layer.objects.active = room
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.0, scale_to_bounds=False)
        bpy.ops.uv.select_all(action="SELECT")
        bpy.ops.uv.average_islands_scale()
        bpy.ops.uv.pack_islands(rotate=True, margin_method="FRACTION", margin=3.0 / texels, shape_method="AABB")
        bpy.ops.object.mode_set(mode="OBJECT")

    def _probe_mesh(self) -> tuple[bpy.types.Object, int]:
        """One 3 cm cube per probe, each face with its own patch of a small image."""
        points = [(x, y, z) for z in PROBE_HEIGHTS for y in PROBES for x in PROBES]
        count = len(points) * 6
        across, px = 32, 4
        verts, faces, uvs = [], [], []
        dirs = [(1, 0, 0), (-1, 0, 0), (0, 0, 1), (0, 0, -1), (0, -1, 0), (0, 1, 0)]  # game's ±x ±y ±z
        i = 0
        for p in points:
            for d in dirs:
                n = Vector(d)
                a = Vector((0, 1, 0)) if abs(n.z) > 0.5 else Vector((0, 0, 1))
                b = n.cross(a)
                c = Vector(p) + n * 0.015
                base = len(verts)
                verts += [(c + (b * q + a * r) * 0.015)[:] for q, r in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
                quad = [base, base + 1, base + 2, base + 3]
                if (Vector(verts[base + 1]) - Vector(verts[base])).cross(Vector(verts[base + 2]) - Vector(verts[base])).dot(n) < 0:
                    quad.reverse()
                faces.append(quad)
                u, v = i % across, i // across
                uvs += [(u / across, v / across), ((u + 1) / across, v / across), ((u + 1) / across, (v + 1) / across), (u / across, (v + 1) / across)]
                i += 1
        assert count <= across * across
        mesh = bpy.data.meshes.new("probes")
        mesh.from_pydata(verts, [], faces)
        layer = mesh.uv_layers.new(name="Light")
        for li, uv in enumerate(uvs):
            layer.data[li].uv = uv
        white = bpy.data.materials.new("probe")
        white.use_nodes = True
        obj = s._link("probes", mesh, white)
        obj.visible_camera = True
        return obj, across * px

    def _bake(self, room: bpy.types.Object, texels: int, samples: int) -> None:
        scene = bpy.context.scene
        scene.render.engine = "CYCLES"
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = "OPTIX"
        prefs.get_devices()
        for device in prefs.devices:
            device.use = device.type == "OPTIX"
        scene.cycles.device = "GPU"
        scene.cycles.samples = samples
        scene.cycles.use_adaptive_sampling = False
        scene.cycles.max_bounces = 6
        scene.cycles.diffuse_bounces = 5
        scene.cycles.sample_clamp_indirect = 4.0
        scene.cycles.caustics_reflective = scene.cycles.caustics_refractive = False
        if scene.world is None:
            scene.world = bpy.data.worlds.new("world")
        scene.world.use_nodes = True
        scene.world.node_tree.nodes["Background"].inputs[0].default_value = (0, 0, 0, 1)
        bake = scene.render.bake
        bake.use_pass_direct, bake.use_pass_indirect, bake.use_pass_color = True, True, False
        bake.margin, bake.margin_type = 6, "EXTEND"
        RAW.mkdir(parents=True, exist_ok=True)
        probes, small = self._probe_mesh()
        targets = [(room, texels, ""), (probes, small, "_probe")]
        for mood in MOODS:
            for m in MOODS:
                for light in self.lights[m]:
                    light.hide_render = light not in self.lights[mood]
            for name, (_, calm, mare) in self.glows.items():
                bsdf = s._materials[name].node_tree.nodes["Principled BSDF"]
                bsdf.inputs["Emission Strength"].default_value = calm if mood == "calm" else mare
            for obj, size, suffix in targets:
                image = bpy.data.images.new(f"{mood}{suffix}", size, size, alpha=False, float_buffer=True)
                image.colorspace_settings.name = "Non-Color"
                for material in obj.data.materials:
                    tree = material.node_tree
                    node = tree.nodes.get("bake") or tree.nodes.new("ShaderNodeTexImage")
                    node.name, node.image = "bake", image
                    tree.nodes.active = node
                obj.data.uv_layers.active = obj.data.uv_layers["Light"]
                bpy.ops.object.select_all(action="DESELECT")
                obj.select_set(True)
                bpy.context.view_layer.objects.active = obj
                bpy.ops.object.bake(type="DIFFUSE")
                pixels = np.empty(size * size * 4, dtype=np.float32)
                image.pixels.foreach_get(pixels)
                np.save(RAW / f"{self.name}_{mood}{suffix}.npy", pixels.reshape(size, size, 4)[..., :3])
        for material in room.data.materials:
            tree = material.node_tree
            tree.nodes.remove(tree.nodes["bake"])
        bpy.data.objects.remove(probes)

    def _write_json(self) -> None:
        turn = Matrix(((1, 0, 0), (0, 0, 1), (0, -1, 0)))  # Z-up to Y-up
        solids = []
        for solid in self.solids:
            loc, quat, scale = solid["m"].decompose()
            k = scale.x
            q = (turn @ quat.to_matrix() @ turn.transposed()).to_quaternion()
            entry = {"t": solid["t"], "p": yup(loc), "q": [round(c, 5) for c in (q.x, q.y, q.z, q.w)]}
            d = solid["d"]
            if solid["t"] == "b":
                entry["d"] = [round(abs(c) * k, 4) for c in (d[0], d[2], d[1])]
            elif solid["t"] == "c":
                entry["d"] = [round(c * k, 4) for c in d]
            else:
                entry["d"] = [c for p in d for c in yup([v * k for v in p])]
            solids.append(entry)
        info = {
            "height": self.h,
            "solids": solids,
            "spawns": [{"at": yup(p["at"]), "size": p["size"]} for p in self.spawns],
            "marks": self.marks,
            "beams": self.beams,
            "glows": {k: {"color": list(c), "calm": a, "mare": b} for k, (c, a, b) in self.glows.items()},
        }
        ROOMS.mkdir(parents=True, exist_ok=True)
        (ROOMS / f"{self.name}.json").write_bytes((json.dumps(info, separators=(",", ":")) + "\n").encode())
