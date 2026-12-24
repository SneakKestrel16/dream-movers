"""Everything that moves: movers, the Lodger, tools, memories and props, in one file.

blender.exe -b --factory-startup --python tools/blender/models.py

Writes public/assets/models/cast.glb, one node per thing, and cast.json with physics shapes and
sizes. Joints are empties the game turns; names are what src/render/puppets.ts looks for.
"""

import json
import math
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import bpy
import furniture as f
import shapes as s
from furniture import BRICK, MUSTARD, PLUM, TEAL, brass, ink, iron
from kit import Kit, yup
from mathutils import Matrix
from shapes import mat

PI = math.pi
things: dict[str, bpy.types.Object] = {}
physics: dict[str, dict] = {}


class Bench(Kit):
    """A Kit whose shapes hang on named joints instead of filling a room."""

    def __init__(self) -> None:
        super().__init__("cast", 1)
        self.root: bpy.types.Object | None = None

    def begin(self, name: str) -> None:
        self.objs, self.solids = [], []
        self.root = s.pivot(name)
        things[name] = self.root

    def joint(self, name: str, at, parent=None, build=None) -> bpy.types.Object:
        """A joint at a place in the thing's own space; build's shapes are made where they belong."""
        self.settle()
        hold = s.pivot(f"{self.root.name}.{name}", at)
        s.parent(hold, parent or self.root)
        if build:
            build()
            for obj in self.objs:
                s.parent(obj, hold)
            self.objs = []
        return hold

    def settle(self) -> None:
        for obj in self.objs:
            s.parent(obj, self.root)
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
        physics[name] = {"size": [round(hi.x - lo.x, 3), round(hi.z - lo.z, 3), round(hi.y - lo.y, 3)], "solids": solids, **facts}


k = Bench()


def glove(at, side: int, skin, size: float = 1.0, down=(0, 0, -1)) -> None:
    """A fat three-fingered glove hanging from at."""
    x, y, z = at
    r = size
    k.blob(
        [((x, y, z - 0.03 * r), 0.062 * r)]
        + [((x + (q - 1) * 0.034 * r, y - 0.01, z - 0.06 * r), (x + (q - 1) * 0.042 * r, y - 0.02, z - 0.125 * r), 0.021 * r) for q in range(3)]
        + [((x - side * 0.05 * r, y - 0.02, z - 0.02 * r), (x - side * 0.085 * r, y - 0.045, z - 0.06 * r), 0.021 * r)],
        skin, 0.016,
    )
    k.ring(0.05 * r, 0.016 * r, (x, y, z + 0.035 * r), skin)


def mover() -> None:
    """A removal man, 1.15 m of felt and overalls."""
    k.begin("mover")
    cloth = mat("weave_team", (1, 1, 1))
    shirt = mat("felt_shirt", (0.90, 0.84, 0.70))
    skin = mat("felt_mover", (0.93, 0.70, 0.56))
    boot = mat("painted_boot", (0.26, 0.17, 0.12))
    white = mat("felt_glove", (0.95, 0.92, 0.84))

    def torso() -> None:
        k.blob([((0, 0, 0.40), 0.20), ((0, -0.03, 0.50), 0.215), ((0, 0, 0.66), 0.155)], cloth, 0.03)
        k.blob([((0, 0, 0.70), 0.158), ((-0.13, 0, 0.71), 0.07), ((0.13, 0, 0.71), 0.07)], shirt, 0.03)
        k.box((0.24, 0.03, 0.17), (0, -0.215, 0.60), cloth, (0.16, 0, 0), 0.025)
        k.box((0.13, 0.02, 0.08), (0, -0.236, 0.60), cloth, (0.16, 0, 0), 0.012)
        for x in (-1, 1):
            k.tube([(x * 0.09, -0.20, 0.67), (x * 0.115, -0.13, 0.79), (x * 0.10, 0.04, 0.80), (x * 0.07, 0.15, 0.68)], 0.021, cloth, 8)
            k.cyl(0.022, 0.022, 0.014, (x * 0.09, -0.222, 0.665), brass(), (PI / 2, 0, 0), segments=16)
        k.text("NOD", 0.055, (0, -0.25, 0.60), shirt, (PI / 2 + 0.16, 0, 0), 0.003)

    body = k.joint("body", (0, 0, 0.36), build=torso)

    def head() -> None:
        k.blob([((0, 0, 0.93), 0.175), ((0, -0.02, 0.86), 0.165), ((-0.175, 0.01, 0.92), 0.042), ((0.175, 0.01, 0.92), 0.042)], skin, 0.025)
        k.ball(0.052, (0, -0.205, 0.905), mat("felt_nose", (0.88, 0.48, 0.40)), (1, 0.9, 0.95))
        k.ball(0.06, (-0.12, -0.135, 0.865), mat("felt_cheek", (0.94, 0.58, 0.48)), (1, 0.45, 0.8), (0, 0, -0.7))
        k.ball(0.06, (0.12, -0.135, 0.865), mat("felt_cheek", (0.94, 0.58, 0.48)), (1, 0.45, 0.8), (0, 0, 0.7))
        # The lamp everyone wears, on a strap
        k.ring(0.172, 0.014, (0, 0, 1.0), mat("weave_strap", (0.32, 0.22, 0.16)), (0.1, 0, 0))
        k.cyl(0.05, 0.04, 0.06, (0, -0.185, 1.03), brass(), (PI / 2, 0, 0))
        k.cyl(0.04, 0.04, 0.012, (0, -0.218, 1.03), mat("glow_lamp", (1.0, 0.93, 0.75), emission=1), (PI / 2, 0, 0))

    top = k.joint("head", (0, 0, 0.78), body, head)
    for side, x in (("l", -1), ("r", 1)):
        def eye(x=x) -> None:
            k.cyl(0.034, 0.034, 0.02, (x * 0.068, -0.19, 0.95), mat("plain_button", (0.09, 0.08, 0.10), 0.25), (PI / 2 - 0.1, 0, x * 0.32), segments=24)
            for q in (-1, 1):
                k.cyl(0.006, 0.006, 0.004, (x * 0.068 + q * 0.011, -0.201, 0.95), shirt, (PI / 2, 0, 0), segments=8)
        k.joint(f"eye_{side}", (x * 0.068, -0.19, 0.95), top, eye)

    # One face each, so friends can tell each other apart
    hair = [mat("felt_hair0", (0.28, 0.18, 0.12)), mat("felt_hair1", (0.80, 0.42, 0.16)), mat("felt_hair2", (0.62, 0.60, 0.58)), mat("felt_hair3", (0.10, 0.09, 0.11))]

    def cap() -> None:
        k.ball(0.2, (0, 0.02, 1.05), cloth, (1.02, 1.08, 0.55))
        k.box((0.24, 0.16, 0.022), (0, -0.2, 1.075), cloth, (0.2, 0, 0), 0.01)
        for m in (-1, 1):
            k.tube([(m * 0.008, -0.205, 0.855), (m * 0.06, -0.205, 0.845), (m * 0.115, -0.175, 0.875)], [0.026, 0.03, 0.008], hair[0], 10)

    def bobble() -> None:
        k.ball(0.19, (0, 0.01, 1.03), cloth, (1, 1, 0.85))
        k.ring(0.178, 0.032, (0, 0.0, 1.01), shirt, (0.1, 0, 0))
        k.ball(0.062, (0, 0.02, 1.215), shirt)
        for m in (-1, 1):
            k.ring(0.052, 0.008, (m * 0.068, -0.198, 0.955), brass(), (PI / 2, 0, m * 0.2))
            k.tube([(m * 0.12, -0.185, 0.96), (m * 0.178, 0.0, 0.95)], 0.006, brass(), 6)
        k.tube([(-0.016, -0.204, 0.96), (0.016, -0.204, 0.96)], 0.006, brass(), 6)

    def bun() -> None:
        k.blob([((0, 0.03, 1.0), 0.18), ((0, 0.1, 0.92), 0.15), ((0, 0.04, 1.17), 0.085)], hair[1], 0.03)
        k.ring(0.075, 0.02, (0, 0.04, 1.125), cloth)
        for x, z in ((-0.09, 0.885), (-0.12, 0.9), (-0.105, 0.865), (0.09, 0.885), (0.12, 0.9), (0.105, 0.865)):
            k.ball(0.007, (x, -0.168 + abs(x) * 0.12, z), mat("felt_freckle", (0.70, 0.36, 0.22)), segments=8)
        for m in (-1, 1):
            k.tube([(m * 0.17, -0.03, 0.98), (m * 0.19, -0.04, 0.85), (m * 0.17, -0.05, 0.76)], [0.03, 0.026, 0.008], hair[1], 8)

    def bowler() -> None:
        k.lathe([(0, 0.2), (0.09, 0.19), (0.15, 0.13), (0.165, 0.03), (0.17, 0.0), (0.25, 0.012), (0.255, 0.028), (0.24, 0.025), (0.165, 0.012)], (0, 0.01, 1.045), hair[3])
        k.ring(0.168, 0.016, (0, 0.01, 1.075), cloth)
        for m in (-1, 1):
            k.tube([(m * 0.03, -0.185, 1.0), (m * 0.08, -0.19, 1.018), (m * 0.13, -0.15, 0.995)], [0.016, 0.022, 0.008], hair[2], 8)
        k.blob([((0, -0.16, 0.80), 0.06), ((-0.07, -0.13, 0.82), 0.05), ((0.07, -0.13, 0.82), 0.05), ((0, -0.15, 0.73), 0.04)], hair[2], 0.02)

    for i, make in enumerate((cap, bobble, bun, bowler)):
        k.joint(f"face{i}", (0, 0, 0.93), top, make)

    for side, x in (("l", -1), ("r", 1)):
        upper = k.joint(f"arm_{side}", (x * 0.17, 0, 0.72), body, lambda x=x: k.tube([(x * 0.17, 0, 0.72), (x * 0.215, 0, 0.62), (x * 0.235, 0, 0.56)], [0.055, 0.05, 0.046], shirt, 14))

        def fore(x=x) -> None:
            k.tube([(x * 0.235, 0, 0.56), (x * 0.245, -0.01, 0.46)], [0.046, 0.04], shirt, 14)
            glove((x * 0.247, -0.01, 0.43), -x, white, 1.12)
        k.joint(f"fore_{side}", (x * 0.235, 0, 0.56), upper, fore)

        def leg(x=x) -> None:
            k.tube([(x * 0.095, 0, 0.36), (x * 0.1, 0, 0.24), (x * 0.1, 0, 0.09)], [0.095, 0.085, 0.082], cloth, 16)
            k.ring(0.078, 0.02, (x * 0.1, 0, 0.10), cloth)
            k.blob([((x * 0.1, 0.0, 0.05), 0.066), ((x * 0.103, -0.08, 0.045), 0.07), ((x * 0.1, 0.035, 0.045), 0.055)], boot, 0.02)
            k.box((0.14, 0.24, 0.024), (x * 0.102, -0.025, 0.012), ink(), bevel=0.01)
        k.joint(f"leg_{side}", (x * 0.095, 0, 0.36), build=leg)
    k.end()

    k.begin("hand")  # seen in first person, reaching from the bottom of the view
    glove((0, 0, 0), 1, white, 1.3)
    k.tube([(0, 0, 0.04), (0, 0.02, 0.4)], [0.055, 0.075], shirt, 14)
    k.end()


def lodger() -> None:
    """He lives here. He has kept everything exactly where it was. He is a lamp, more or less."""
    k.begin("lodger")
    coat = mat("felt_coat", (0.24, 0.29, 0.24))
    lining = mat("velvet_lining", (0.45, 0.10, 0.14))
    glove_m = mat("felt_glove", (0.95, 0.92, 0.84))
    stripe = mat("weave_trouser", (0.27, 0.24, 0.28))

    def torso() -> None:
        def skirt(u: float, v: float):
            a = u * 2 * PI
            r = [0.20, 0.27, 0.24, 0.30, 0.42][min(4, int(v * 4))] * (1 - (v * 4 % 1)) + [0.27, 0.24, 0.30, 0.42, 0.42][min(4, int(v * 4))] * (v * 4 % 1)
            fold = 1 + 0.10 * v * v * math.sin(a * 9 + v * 2)
            return (-math.cos(a) * r * fold * 1.05, math.sin(a) * r * fold * 0.78, 2.32 - v * 1.35)
        k.surface(skirt, 90, 30, [coat])
        k.blob([((-0.25, 0, 2.26), 0.11), ((0.25, 0, 2.26), 0.11), ((0, 0, 2.27), 0.17)], coat, 0.04)
        for m in (-1, 1):
            k.box((0.13, 0.03, 0.55), (m * 0.095, -0.235, 1.98), lining, (0.02, m * -0.22, m * 0.25), 0.012)
        for i in range(4):
            k.cyl(0.028, 0.028, 0.02, (0.03, -0.235 - i * 0.012, 1.66 - i * 0.15), brass(), (PI / 2, 0, 0), segments=18)
        k.box((0.1, 0.03, 0.16), (0, -0.215, 2.2), glove_m, bevel=0.01)
        k.blob([((-0.055, -0.24, 2.27), 0.04), ((0.055, -0.24, 2.27), 0.04), ((0, -0.25, 2.27), 0.022)], lining, 0.015)
        # Things he has rescued, hanging off him
        for x, z in ((-0.33, 1.25), (0.34, 1.35)):
            k.tube([(x * 0.7, -0.12, z + 0.4), (x, -0.16, z + 0.06)], 0.006, brass(), 6)
        k.put(lambda: f.clock(k, 0.09, 3, 33), (-0.33, -0.17, 1.12))
        k.box((0.05, 0.02, 0.13), (0.34, -0.17, 1.33), brass(), bevel=0.01)

    body = k.joint("body", (0, 0, 1.15), build=torso)

    def neck() -> None:
        k.tube([(0, 0, 2.3), (0, -0.02, 2.5), (0, -0.04, 2.72)], 0.028, brass(), 12)
        for z in (2.36, 2.46, 2.56):
            k.ring(0.034, 0.012, (0, -0.01, z), brass())
    stem = k.joint("neck", (0, 0, 2.3), body, neck)

    def shade() -> None:
        cloth = mat("glow_shade", (1.0, 0.74, 0.42), emission=1)

        def pleat(u: float, v: float, grow: float = 0.0):
            a = u * 2 * PI
            r = (0.17 + 0.20 * v ** 1.2 + grow) * (1 + 0.022 * math.sin(a * 36))
            return (-math.cos(a) * r, -0.04 + math.sin(a) * r, 3.13 - v * 0.42)
        k.surface(lambda u, v: pleat(u, v), 144, 6, [cloth])
        k.surface(lambda u, v: pleat(u, v, -0.012), 144, 6, [cloth], flip=True)
        for z, r in ((3.13, 0.17), (2.71, 0.37)):
            k.ring(r, 0.013, (0, -0.04, z), lining)
        for i in range(40):  # a fringe that is almost teeth
            a = i / 40 * 2 * PI
            k.cyl(0.004, 0.012, 0.085, (math.cos(a) * 0.37, -0.04 + math.sin(a) * 0.37, 2.665), brass(), segments=6)
        k.ball(0.055, (0, -0.04, 3.16), brass())
    head = k.joint("head", (0, -0.04, 2.72), stem, shade)

    def bulb() -> None:
        k.ball(0.10, (0, -0.04, 2.90), mat("glow_bulb", (1.0, 0.9, 0.7), emission=1), (1, 1, 1.15))
    k.joint("bulb", (0, -0.04, 2.9), head, bulb)

    def jaw() -> None:
        k.ball(0.13, (0, -0.06, 2.76), mat("plain_throat", (0.20, 0.05, 0.07)), (1.35, 1, 0.55))
        for i in range(16):
            a = i / 16 * 2 * PI
            k.cyl(0.018, 0.004, 0.07, (math.cos(a) * 0.155, -0.06 + math.sin(a) * 0.115, 2.755), mat("plain_tooth", (0.95, 0.90, 0.76), 0.2), segments=8)
    k.joint("jaw", (0, -0.04, 2.8), head, jaw)

    for side, x in (("l", -1), ("r", 1)):
        upper = k.joint(f"arm_{side}", (x * 0.31, 0, 2.24), body, lambda x=x: k.tube([(x * 0.29, 0, 2.27), (x * 0.38, 0.02, 1.95), (x * 0.42, 0.02, 1.58)], [0.085, 0.07, 0.055], coat, 16))

        def fore(x=x) -> None:
            k.tube([(x * 0.42, 0.02, 1.60), (x * 0.43, -0.03, 1.25), (x * 0.43, -0.05, 0.95)], [0.056, 0.05, 0.062], coat, 16)
            k.ring(0.06, 0.018, (x * 0.43, -0.05, 0.95), lining)
            hx, hz = x * 0.43, 0.86
            k.blob(
                [((hx, -0.05, hz), 0.055), ((hx, -0.055, hz - 0.07), 0.05)]
                + [((hx + (q - 1.5) * 0.027, -0.06, hz - 0.1), (hx + (q - 1.5) * 0.04, -0.075, hz - 0.22), 0.015) for q in range(4)]
                + [((hx + (q - 1.5) * 0.04, -0.075, hz - 0.22), (hx + (q - 1.5) * 0.043, -0.045, hz - 0.36), 0.011) for q in range(4)]
                + [((hx - x * 0.04, -0.07, hz - 0.03), (hx - x * 0.09, -0.1, hz - 0.14), 0.015)],
                glove_m, 0.014,
            )
        k.joint(f"fore_{side}", (x * 0.42, 0.02, 1.59), upper, fore)
        thigh = k.joint(f"leg_{side}", (x * 0.13, 0, 1.18), build=lambda x=x: k.tube([(x * 0.13, 0, 1.2), (x * 0.14, -0.02, 0.62)], [0.08, 0.055], stripe, 14))

        def shin(x=x) -> None:
            k.tube([(x * 0.14, -0.02, 0.63), (x * 0.14, 0.02, 0.1)], [0.055, 0.045], stripe, 14)
            k.blob([((x * 0.14, 0.02, 0.06), 0.065), ((x * 0.14, -0.1, 0.05), 0.07), ((x * 0.14, -0.2, 0.05), 0.055)], mat("velvet_slipper", PLUM), 0.025)
            k.ball(0.035, (x * 0.14, -0.2, 0.13), glove_m, segments=14)
        k.joint(f"shin_{side}", (x * 0.14, -0.02, 0.63), thigh, shin)
    k.end()


def eyes(at_l, at_r, size: float, tilt: float = 0.0) -> None:
    """A tool's face: two eyes and a brow over each, which come down as it takes offence."""
    for side, at in (("l", at_l), ("r", at_r)):
        x = -1 if side == "l" else 1

        def eye(at=at) -> None:
            k.ball(size, at, mat("plain_eye", (0.95, 0.93, 0.86), 0.18), segments=20)
            k.ball(size * 0.5, (at[0], at[1] - size * 0.68, at[2]), ink(), segments=14)
        k.joint(f"eye_{side}", at, None, eye)
        k.joint(f"brow_{side}", (at[0], at[1] - size * 0.4, at[2] + size * 1.15), None,
                lambda at=at, x=x: k.box((size * 2.1, size * 0.8, size * 0.55), (at[0], at[1] - size * 0.4, at[2] + size * 1.15), mat("felt_brow", (0.16, 0.12, 0.12)), bevel=size * 0.2))


def tools() -> None:
    """Three tools with grudges. Each points along -Y, its grip near the origin."""
    k.begin("belittler")  # a gramophone horn that talks things down
    k.box((0.10, 0.34, 0.13), (0, 0.02, 0.05), mat("boards_stock", (0.9, 0.7, 0.55)), bevel=0.03)
    k.tube([(0, 0.08, 0.0), (0, 0.13, -0.16)], [0.036, 0.03], mat("weave_strap", (0.32, 0.22, 0.16)), 12)
    k.tube([(0, 0.12, 0.11), (0, 0.16, 0.2), (0, 0.06, 0.25), (0, -0.08, 0.2)], [0.02, 0.024, 0.03, 0.04], brass(), 14)
    k.lathe([(0.04, 0), (0.05, 0.08), (0.08, 0.17), (0.15, 0.26), (0.225, 0.3), (0.232, 0.29), (0.15, 0.245), (0.07, 0.15), (0.03, 0.02)], (0, -0.06, 0.21), brass(), (PI / 2 + 0.06, 0, 0))
    k.ring(0.23, 0.012, (0, -0.36, 0.19), mat("painted_red2", (0.70, 0.16, 0.14)), (PI / 2 + 0.06, 0, 0))
    k.cyl(0.05, 0.05, 0.03, (0.066, 0.03, 0.05), brass(), (0, PI / 2, 0))
    k.tube([(0.08, 0.03, 0.05), (0.13, 0.03, 0.05), (0.13, 0.03, 0.12)], 0.008, iron(), 8)
    eyes((-0.055, 0.10, 0.165), (0.055, 0.10, 0.165), 0.042)
    k.end()

    k.begin("gulp")  # a vacuum cleaner that swallows first and asks later
    green = mat("painted_gulp", (0.30, 0.52, 0.42))
    k.blob([((0, 0.05, 0.05), 0.15), ((0, 0.18, 0.06), 0.16), ((0, 0.3, 0.07), 0.12)], mat("weave_bag", (0.62, 0.30, 0.26)), 0.03)
    k.cyl(0.155, 0.13, 0.16, (0, -0.06, 0.05), green, (PI / 2, 0, 0))
    k.ring(0.15, 0.018, (0, 0.02, 0.05), brass(), (PI / 2, 0, 0))
    k.tube([(0, -0.12, 0.05), (0, -0.26, 0.04), (0, -0.36, 0.03)], [0.085, 0.065, 0.08], iron(), 16)
    k.lathe([(0.075, 0), (0.12, 0.07), (0.165, 0.13), (0.155, 0.135), (0.1, 0.07), (0.05, 0)], (0, -0.34, 0.03), mat("painted_red2", (0.70, 0.16, 0.14)), (PI / 2, 0, 0))
    for i in range(12):
        a = i / 12 * 2 * PI
        k.cyl(0.0, 0.018, 0.05, (math.cos(a) * 0.135, -0.46, 0.03 + math.sin(a) * 0.135), mat("plain_tooth", (0.95, 0.90, 0.76), 0.2), (PI / 2, 0, 0), segments=8)
    k.tube([(0, 0.02, 0.18), (0, 0.06, 0.28), (0, 0.2, 0.28), (0, 0.26, 0.19)], 0.022, green, 12)
    eyes((-0.07, -0.05, 0.195), (0.07, -0.05, 0.195), 0.045)
    k.end()

    k.begin("upsy")  # a balloon pump with ambitions
    k.cyl(0.055, 0.055, 0.34, (0, -0.02, 0.05), mat("painted_upsy", (0.30, 0.42, 0.66)), (PI / 2, 0, 0))
    for y in (-0.19, 0.0, 0.15):
        k.ring(0.057, 0.012, (0, y, 0.05), brass(), (PI / 2, 0, 0))
    k.cyl(0.014, 0.014, 0.2, (0, 0.24, 0.05), iron(), (PI / 2, 0, 0))
    k.box((0.2, 0.035, 0.035), (0, 0.34, 0.05), mat("boards_stock", (0.9, 0.7, 0.55)), bevel=0.014)
    k.tube([(0, 0.05, 0.0), (0, 0.09, -0.16)], [0.034, 0.028], mat("weave_strap", (0.32, 0.22, 0.16)), 12)
    k.tube([(0, -0.19, 0.05), (0, -0.27, 0.05), (0, -0.33, 0.07)], [0.03, 0.02, 0.026], brass(), 12)
    k.ball(0.075, (0, -0.41, 0.10), mat("plain_rubberred", (0.86, 0.20, 0.18), 0.25), (0.9, 1.1, 0.95))
    k.cyl(0.05, 0.05, 0.02, (0.06, -0.05, 0.10), mat("paper_dial", (1.0, 0.97, 0.88)), (0, PI / 2, 0))
    eyes((-0.045, 0.02, 0.125), (0.045, 0.02, 0.125), 0.036)
    k.end()

    k.begin("balloon")
    k.lathe([(0, 0.62), (0.1, 0.605), (0.2, 0.53), (0.245, 0.4), (0.22, 0.25), (0.12, 0.1), (0.03, 0.02), (0.045, 0), (0, 0)], (0, 0, 0), mat("plain_balloon", (1, 1, 1), 0.18))
    k.end()

    k.begin("tuft")  # one of the clots of dust he leaves
    k.blob([((0, 0, 0.06), 0.07), ((0.07, 0.02, 0.05), 0.05), ((-0.06, 0.03, 0.05), 0.05)], mat("felt_dust", (0.42, 0.40, 0.42)), 0.02)
    k.end()


def memories() -> None:
    wood = mat("boards_dark", (0.75, 0.50, 0.42))

    k.begin("photo")
    k.box((0.52, 0.05, 0.42), (0, 0, 0.21), brass(), bevel=0.02)
    k.box((0.44, 0.052, 0.34), (0, -0.004, 0.21), mat("paper_sepia", (0.78, 0.66, 0.48)), bevel=0)
    for row in range(2):
        for i in range(5):
            x, z = -0.16 + i * 0.08, 0.15 + row * 0.1
            odd = row == 0 and i == 3
            k.ball(0.026, (x, -0.032, z + 0.03 - (0.02 if odd else 0)), mat("felt_puppet", (0.88, 0.76, 0.62)), (1, 0.4, 1.1), segments=12)
            k.box((0.05, 0.012, 0.05), (x, -0.031, z - 0.015), mat("felt_red3", (0.8, 0.2, 0.16)) if odd else mat("felt_uniform", (0.26, 0.28, 0.36)), bevel=0.01)
    k.block((0.52, 0.09, 0.42), (0, 0, 0.21))
    k.end(size_class="small", mass=3, value=3)

    k.begin("trophy")
    k.box((0.2, 0.2, 0.1), (0, 0, 0.05), wood, bevel=0.015)
    k.lathe([(0, 0), (0.08, 0), (0.03, 0.05), (0.025, 0.12), (0.09, 0.2), (0.135, 0.32), (0.14, 0.42), (0.125, 0.42), (0.11, 0.3), (0, 0.2)], (0, 0, 0.1), mat("metal_silver", (0.86, 0.87, 0.90), 0.2, 1.0))
    for m in (-1, 1):
        k.tube([(m * 0.12, 0, 0.47), (m * 0.21, 0, 0.45), (m * 0.2, 0, 0.35), (m * 0.09, 0, 0.31)], 0.013, mat("metal_silver", (0.86, 0.87, 0.90), 0.2, 1.0), 10)
    k.text("2nd", 0.08, (0, -0.103, 0.05), brass(), depth=0.004)
    k._solid("c", (0, 0, 0.26), (0, 0, 0), [0.14, 0.26])
    k.end(size_class="small", mass=4, value=4)

    k.begin("goldfish")
    glass = mat("plain_glass", (0.62, 0.80, 0.86), 0.05)
    k.lathe([(0, 0), (0.12, 0), (0.2, 0.09), (0.21, 0.2), (0.16, 0.3), (0.13, 0.32), (0.15, 0.345)], (0, 0, 0), glass)
    k.ball(0.18, (0, 0, 0.16), mat("glow_bowl", (0.30, 0.62, 0.72), emission=1), (1, 1, 0.75))
    k.joint("fish", (0, 0, 0.3), None, lambda: (k.ball(0.055, (0, 0, 0.31), mat("plain_fish", (0.98, 0.46, 0.12), 0.3), (0.75, 1.5, 0.9)), k.cyl(0.05, 0.0, 0.07, (0, 0.11, 0.31), mat("plain_fish", (0.98, 0.46, 0.12), 0.3), (PI / 2, 0, 0), segments=10), k.text("x", 0.05, (0.035, -0.04, 0.32), ink(), (PI / 2, 0, PI / 2))))
    k._solid("c", (0, 0, 0.17), (0, 0, 0), [0.2, 0.17])
    k.end(size_class="small", mass=4, value=6, fragile=2.2)

    k.begin("globe")
    k.lathe([(0, 0), (0.17, 0), (0.17, 0.05), (0.13, 0.12), (0, 0.12)], (0, 0, 0), wood)
    k.ball(0.17, (0, 0, 0.25), glass)
    k.ball(0.15, (0, 0, 0.235), mat("plain_snow", (0.92, 0.95, 1.0), 0.6), (1, 1, 0.5), segments=20)
    for x, tone in ((-0.03, (0.75, 0.2, 0.25)), (0.035, (0.2, 0.3, 0.6))):
        k.cyl(0.024, 0.014, 0.08, (x, -0.03, 0.31), mat(f"felt_lover{int(x > 0)}", tone), segments=12)
        k.ball(0.018, (x, -0.03, 0.365), mat("felt_puppet", (0.88, 0.76, 0.62)), segments=12)
    k._solid("c", (0, 0, 0.21), (0, 0, 0), [0.17, 0.21])
    k.end(size_class="small", mass=3, value=7, fragile=2.6)

    k.begin("phone")  # it still has one new message
    red = mat("plain_phone", (0.72, 0.10, 0.10), 0.22)
    k.box((0.4, 0.32, 0.12), (0, 0, 0.06), red, bevel=0.04)
    k.box((0.3, 0.22, 0.12), (0, 0.02, 0.15), red, bevel=0.05)
    k.cyl(0.1, 0.1, 0.03, (0, -0.10, 0.155), mat("paper_dial", (1.0, 0.97, 0.88)), (0.6, 0, 0))
    k.ring(0.075, 0.016, (0, -0.108, 0.17), ink(), (0.6, 0, 0))
    k.joint("handset", (0, 0.03, 0.25), None, lambda: (k.tube([(-0.2, 0.03, 0.24), (-0.1, 0.03, 0.275), (0.1, 0.03, 0.275), (0.2, 0.03, 0.24)], [0.05, 0.026, 0.026, 0.05], red, 14), k.ball(0.058, (-0.21, 0.03, 0.225), red), k.ball(0.058, (0.21, 0.03, 0.225), red)))
    k.block((0.46, 0.32, 0.28), (0, 0, 0.14))
    k.end(size_class="small", mass=4, value=5)

    k.begin("cake")  # the birthday nobody came to
    cream, pink = mat("plain_icing", (0.97, 0.92, 0.84), 0.5), mat("plain_pinkicing", (0.93, 0.56, 0.62), 0.45)
    k.cyl(0.46, 0.46, 0.03, (0, 0, 0.015), mat("metal_silver", (0.86, 0.87, 0.90), 0.2, 1.0), segments=40)
    for z, r in ((0.13, 0.4), (0.33, 0.29), (0.5, 0.19)):
        k.cyl(r, r, 0.19, (0, 0, z), cream, segments=40)
        for i in range(int(r * 50)):
            a = i / int(r * 50) * 2 * PI
            k.ball(0.034, (math.cos(a) * r, math.sin(a) * r, z - 0.08), pink, segments=10)
            k.cyl(0.018, 0.026, 0.05 + 0.05 * ((i * 7) % 3), (math.cos(a + 0.1) * r * 1.01, math.sin(a + 0.1) * r * 1.01, z + 0.06), pink, segments=8)
    for i in range(5):
        a = i / 5 * 2 * PI
        x, y = math.cos(a) * 0.12, math.sin(a) * 0.12
        k.cyl(0.013, 0.013, 0.13, (x, y, 0.65), mat(f"painted_candle{i % 3}", (TEAL, MUSTARD, BRICK)[i % 3]), segments=10)
        k.ball(0.017, (x, y, 0.735), mat("glow_flame", (1.0, 0.66, 0.24), emission=1), (1, 1, 1.9), segments=10)
    k._solid("c", (0, 0, 0.15), (0, 0, 0), [0.44, 0.15])
    k._solid("c", (0, 0, 0.45), (0, 0, 0), [0.27, 0.16])
    k.end(size_class="medium", mass=10, value=8, fragile=3.2)

    k.begin("jack")
    k.box((0.5, 0.5, 0.5), (0, 0, 0.25), mat("painted_jack", (0.24, 0.42, 0.62)), bevel=0.03)
    for q in range(4):
        a = q * PI / 2
        k.text("?!%&"[q], 0.34, (math.sin(a) * 0.252, -math.cos(a) * 0.252, 0.25), mat("painted_yellow", MUSTARD), (PI / 2, 0, a), 0.008)
    k.tube([(0.25, 0, 0.25), (0.34, 0, 0.25), (0.34, 0, 0.36)], 0.014, brass(), 8)
    k.ball(0.03, (0.34, 0, 0.38), mat("painted_red2", (0.70, 0.16, 0.14)), segments=14)
    k.joint("lid", (0, 0.25, 0.5), None, lambda: k.box((0.5, 0.5, 0.03), (0, 0, 0.515), mat("painted_yellow", MUSTARD), bevel=0.012))

    def clown() -> None:
        for i in range(6):
            k.ring(0.1, 0.014, (0, 0, 0.08 + i * 0.06), iron())
        k.blob([((0, 0, 0.5), 0.13), ((0, -0.02, 0.44), 0.11)], mat("felt_white", (0.95, 0.92, 0.88)), 0.025)
        k.ball(0.045, (0, -0.15, 0.49), mat("plain_rednose", (0.85, 0.10, 0.10), 0.2), segments=16)
        for m in (-1, 1):
            k.ball(0.03, (m * 0.055, -0.115, 0.545), ink(), segments=14)
            k.ball(0.07, (m * 0.14, 0, 0.56), mat("felt_orange", (0.93, 0.45, 0.12)), segments=16)
        k.tube([(-0.09, -0.105, 0.43), (0, -0.14, 0.395), (0.09, -0.105, 0.43)], 0.014, mat("plain_rednose", (0.85, 0.10, 0.10), 0.2), 8)
        k.cyl(0.09, 0.0, 0.2, (0, 0, 0.7), mat("painted_yellow", MUSTARD))
    k.joint("clown", (0, 0, 0.1), None, clown)
    k.block((0.5, 0.5, 0.53), (0, 0, 0.265))
    k.end(size_class="medium", mass=9, value=7)

    k.begin("postbox")  # everything he never sent
    post = mat("painted_post", (0.76, 0.14, 0.12))
    k.cyl(0.25, 0.25, 0.85, (0, 0, 0.45), post)
    k.cyl(0.28, 0.28, 0.08, (0, 0, 0.04), ink())
    k.lathe([(0, 0.13), (0.15, 0.11), (0.26, 0.05), (0.3, 0.0), (0.29, -0.03), (0.2, -0.03)], (0, 0, 0.9), post)
    k.box((0.27, 0.06, 0.05), (0, -0.235, 0.74), ink(), bevel=0.01)
    k.box((0.24, 0.02, 0.16), (0, -0.25, 0.5), mat("paper_dial", (1.0, 0.97, 0.88)), bevel=0.004)
    k.text("SORRY", 0.06, (0, -0.263, 0.52), ink())
    for i in range(6):
        k.box((0.2, 0.13, 0.008), (0.02 * (i - 3), -0.27 - 0.02 * (i % 3), 0.735 + 0.012 * i - 0.03), mat("paper_letter", (0.97, 0.94, 0.86)), (0.3 * (i % 3) - 0.3, 0.1 * i - 0.25, 0.2 * i - 0.5), 0.002)
    k._solid("c", (0, 0, 0.5), (0, 0, 0), [0.28, 0.5])
    k.end(size_class="medium", mass=14, value=9)

    k.begin("clock")  # father's, and still ticking
    k.box((0.62, 0.42, 0.42), (0, 0, 0.21), wood, bevel=0.03)
    k.box((0.44, 0.32, 1.1), (0, 0, 0.95), wood, bevel=0.03)
    k.box((0.3, 0.02, 0.8), (0, -0.162, 0.95), mat("plain_darkglass", (0.12, 0.14, 0.17), 0.08), bevel=0.005)
    k.box((0.62, 0.42, 0.6), (0, 0, 1.75), wood, bevel=0.03)
    k.put(lambda: f.clock(k, 0.23, 7, 5), (0, -0.2, 1.52))
    k.box((0.7, 0.48, 0.07), (0, 0, 2.06), wood, bevel=0.025)
    for m in (-1, 1):
        k.tube([(m * 0.32, -0.1, 2.08), (m * 0.2, -0.1, 2.24), (m * 0.06, -0.1, 2.2), (m * 0.09, -0.1, 2.12)], 0.03, wood, 10)
    k.ball(0.05, (0, -0.1, 2.24), brass())
    k.joint("pendulum", (0, -0.19, 1.35), None, lambda: (k.cyl(0.008, 0.008, 0.5, (0, -0.19, 1.1), brass(), segments=8), k.cyl(0.07, 0.07, 0.02, (0, -0.19, 0.84), brass(), (PI / 2, 0, 0))))
    k.block((0.62, 0.42, 0.42), (0, 0, 0.21))
    k.block((0.44, 0.34, 1.1), (0, 0, 0.95))
    k.block((0.66, 0.46, 0.6), (0, 0, 1.78))
    k.end(size_class="large", mass=34, value=13)

    k.begin("piano")  # seven years of lessons
    dark = mat("painted_piano", (0.24, 0.13, 0.12))
    k.box((1.5, 0.42, 1.1), (0, 0.12, 0.6), dark, bevel=0.03)
    k.box((1.56, 0.5, 0.05), (0, 0.12, 1.17), dark, bevel=0.02)
    k.box((1.5, 0.36, 0.1), (0, -0.24, 0.62), dark, bevel=0.03)
    for m in (-1, 1):
        k.box((0.09, 0.4, 0.2), (m * 0.71, -0.24, 0.72), dark, bevel=0.03)
        k.lathe([(0, 0), (0.05, 0), (0.03, 0.08), (0.055, 0.3), (0.04, 0.5), (0, 0.5)], (m * 0.68, -0.36, 0.06), dark, segments=16)
        k.tube([(m * 0.45, -0.1, 0.98), (m * 0.45, -0.2, 0.96), (m * 0.45, -0.2, 1.02)], 0.012, brass(), 8)
        k.cyl(0.02, 0.02, 0.12, (m * 0.45, -0.2, 1.08), mat("plain_wax", (0.95, 0.9, 0.78), 0.4), segments=12)
    ivory = mat("plain_tooth", (0.95, 0.90, 0.76), 0.2)
    for i in range(24):
        k.box((0.052, 0.22, 0.03), (-0.62 + i * 0.054, -0.28, 0.685 - (0.02 if i in (6, 15) else 0)), ivory, bevel=0.004)
        if i % 7 not in (2, 6):
            k.box((0.028, 0.13, 0.03), (-0.593 + i * 0.054, -0.24, 0.71), ink(), bevel=0.004)
    k.box((0.5, 0.03, 0.3), (0, -0.115, 0.94), mat("paper_exam", (0.97, 0.95, 0.88)), (-0.12, 0, 0), 0.003)
    k.text("scales. AGAIN", 0.06, (0, -0.137, 0.98), ink(), (PI / 2 - 0.12, 0, 0))
    for m in (-1, 1):
        k.cyl(0.05, 0.05, 0.04, (m * 0.65, 0.12, 0.03), brass(), (0, PI / 2, 0), segments=16)
    k.block((1.5, 0.46, 1.2), (0, 0.12, 0.6))
    k.block((1.5, 0.38, 0.14), (0, -0.24, 0.64))
    k.block((1.4, 0.06, 0.55), (0, -0.36, 0.3))
    k.end(size_class="large", mass=52, value=16)

    k.begin("horse")  # it was never this big
    fur = mat("painted_horse", (0.86, 0.80, 0.70))
    k.blob([((0, -0.3, 0.75), 0.22), ((0, 0.3, 0.76), 0.23), ((0, 0, 0.74), 0.21), ((0, -0.45, 0.95), 0.15), ((0, -0.52, 1.12), 0.13), ((0, -0.62, 1.2), 0.13), ((0, -0.78, 1.12), 0.09), ((-0.07, -0.55, 1.36), 0.035), ((0.07, -0.55, 1.36), 0.035)], fur, 0.05)
    for x in (-1, 1):
        for y, out in ((-0.32, -0.16), (0.34, 0.16)):
            k.tube([(x * 0.12, y, 0.66), (x * 0.17, y + out, 0.4), (x * 0.2, y + out * 1.4, 0.16)], [0.09, 0.055, 0.05], fur, 12)
            k.cyl(0.06, 0.055, 0.08, (x * 0.2, y + out * 1.45, 0.14), ink())
        k.tube([(x * 0.2, -0.85, 0.22), (x * 0.2, -0.5, 0.08), (x * 0.2, 0, 0.03), (x * 0.2, 0.5, 0.08), (x * 0.2, 0.85, 0.22)], 0.035, mat("painted_red2", (0.70, 0.16, 0.14)), 10)
        k.ball(0.03, (x * 0.115, -0.66, 1.24), ink(), segments=14)
    for y in (-0.35, 0.35):
        k.box((0.45, 0.07, 0.03), (0, y, 0.09), mat("painted_red2", (0.70, 0.16, 0.14)), bevel=0.01)
    for i in range(9):
        k.ball(0.055, (0, -0.42 + 0.02 * i - 0.004 * i * i, 1.38 - i * 0.065), mat("felt_mane", (0.40, 0.22, 0.14)), segments=12)
    k.tube([(0, 0.48, 0.86), (0, 0.66, 0.8), (0, 0.72, 0.55)], [0.05, 0.06, 0.02], mat("felt_mane", (0.40, 0.22, 0.14)), 10)
    k.box((0.36, 0.36, 0.05), (0, 0.02, 0.96), mat("velvet_saddle", (0.70, 0.14, 0.16)), bevel=0.02)
    k.block((0.46, 1.5, 0.16), (0, 0, 0.1))
    k.block((0.42, 1.0, 0.65), (0, 0, 0.62))
    k.block((0.24, 0.42, 0.55), (0, -0.58, 1.14))
    k.end(size_class="large", mass=30, value=12)


def props() -> None:
    k.begin("parcel")  # how the dream returns people
    brown = mat("card_box", (0.95, 0.92, 0.88))
    k.box((0.9, 0.04, 0.8), (0, 0.41, 0.42), brown, bevel=0.01)
    k.box((0.04, 0.8, 0.8), (-0.43, 0, 0.42), brown, bevel=0.01)
    k.box((0.04, 0.8, 0.8), (0.43, 0, 0.42), brown, bevel=0.01)
    k.box((0.9, 0.8, 0.04), (0, 0, 0.03), brown, bevel=0.01)
    k.box((0.9, 0.04, 0.8), (0, -0.41, 0.42), brown, bevel=0.01)
    k.text("RETURN TO", 0.13, (0, -0.432, 0.56), mat("painted_red2", (0.70, 0.16, 0.14)), (PI / 2, 0.06, 0), 0.002)
    k.text("SENDER", 0.17, (0, -0.432, 0.40), mat("painted_red2", (0.70, 0.16, 0.14)), (PI / 2, 0.06, 0), 0.002)
    for side, x in (("l", -1), ("r", 1)):
        k.joint(f"flap_{side}", (x * 0.43, 0, 0.82), None, lambda x=x: k.box((0.43, 0.82, 0.02), (x * 0.215, 0, 0.83), brown, bevel=0.006))
    k.end()

    k.begin("plug")  # a door that goes nowhere, for the edge of the dream
    door = mat("painted_door", (0.38, 0.24, 0.30))
    k.box((2.44, 0.2, 3.04), (0, 0, 1.5), door, bevel=0.02)
    for x in (-0.58, 0.58):
        for z, h in ((0.75, 0.95), (2.05, 1.25)):
            k.box((0.85, 0.05, h), (x, -0.11, z), door, bevel=0.03)
            k.box((0.65, 0.05, h - 0.2), (x, -0.13, z), door, bevel=0.03)
    k.ball(0.075, (0.98, -0.2, 1.3), brass())
    k.cyl(0.05, 0.05, 0.03, (0.98, -0.12, 1.3), brass(), (PI / 2, 0, 0))
    k.box((0.7, 0.04, 0.24), (0, -0.13, 2.62), brass(), bevel=0.015)
    k.text("NOT YET", 0.14, (0, -0.155, 2.62), ink())
    for i in range(3):
        k.box((2.6, 0.07, 0.26), (0, -0.2 - 0.03 * i, 0.8 + i * 0.62), mat("boards_plank", (0.9, 0.75, 0.6)), (0, (-0.22, 0.16, -0.1)[i], 0), 0.02)
    k.end()


def shade_ao() -> None:
    """Bakes soft contact shade into vertex colour, with the things apart so none shades another.

    On the processor: for meshes this small, starting the graphics card costs more than the work.
    """
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.render.threads_mode = "FIXED"
    scene.render.threads = max(1, (os.cpu_count() or 2) // 2)
    scene.cycles.samples = 48
    if scene.world is None:
        scene.world = bpy.data.worlds.new("world")
    scene.world.light_settings.distance = 0.35
    scene.render.bake.target = "VERTEX_COLORS"
    bpy.ops.object.select_all(action="DESELECT")
    for i, root in enumerate(things.values()):
        root.location.x = i * 10
        for obj in root.children_recursive:
            if obj.type == "MESH":
                layer = obj.data.color_attributes.new("shade", "FLOAT_COLOR", "POINT")
                obj.data.color_attributes.active_color = layer
                obj.select_set(True)
                bpy.context.view_layer.objects.active = obj
    s._refresh()
    bpy.ops.object.bake(type="AO")
    for root in things.values():
        root.location.x = 0
    s._refresh()


def main() -> None:
    for build in (mover, lodger, tools, memories, props):
        build()
    for root in things.values():
        s.consolidate(root)
        for obj in root.children_recursive:
            if obj.type == "MESH":
                s.box_uv(obj)
    shade_ao()
    s.export(s.MODELS / "cast.glb", list(things.values()))
    (s.MODELS / "cast.json").write_bytes((json.dumps(physics, separators=(",", ":")) + "\n").encode())
    print("[cast]", len(things), "things", sum(len(o.data.polygons) for o in bpy.data.objects if o.type == "MESH"), "faces")


if __name__ == "__main__":
    main()
