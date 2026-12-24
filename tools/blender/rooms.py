"""The rooms of Mr. Pim's nightmare. Run headless, one room per process:

blender.exe -b --factory-startup --python tools/blender/rooms.py -- <room> [--samples=N] [--texels=N]

Then tools/encode.py. tools/bake.sh does both for every room.
"""

import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import bpy
import furniture as f
from furniture import BRICK, CREAM, MUSTARD, PLUM, SKIN, TEAL, WALNUT, brass, ink, iron
from kit import DOOR_H, DOOR_W, Kit
from shapes import mat

PI = math.pi
MOON = (0.62, 0.76, 1.0)
WARM = (1.0, 0.70, 0.38)
SICK = (0.55, 0.95, 0.35)
RED = (1.0, 0.16, 0.10)


def sleeper(k: Kit) -> None:
    """The middle of the dream: Mr. Pim himself, enormous, asleep in his own bed."""
    cream = mat("painted_cream", CREAM)
    walnut = mat("painted_walnut", WALNUT)
    k.shell(mat("damask_night", (0.36, 0.50, 0.68)), mat("boards_floor"), mat("plaster_night", (0.55, 0.62, 0.75)), cream, lower=mat("painted_panel", (0.30, 0.42, 0.50)), rail=1.25)
    k.box((8.4, 10.6, 0.03), (0, -0.2, 0.015), mat("carpet_rug"), bevel=0.01)

    # Bed
    k.box((5.4, 8.2, 0.6), (0, 0, 0.62), walnut, bevel=0.08)
    k.box((5.1, 7.9, 0.55), (0, 0, 1.12), mat("weave_sheet", (0.92, 0.89, 0.82)), bevel=0.2)
    k.block((5.4, 8.2, 1.5), (0, 0, 0.75))
    for x in (-2.6, 2.6):
        for y, top in ((-4.0, 2.3), (4.05, 4.5)):
            k.lathe([(0.0, 0), (0.24, 0), (0.24, 0.3), (0.15, 0.42), (0.2, 0.7), (0.2, 1.2), (0.12, 1.35), (0.16, 1.6), (0.13, top - 0.3), (0.2, top - 0.2), (0.0, top - 0.1)], (x, y, 0), walnut)
            k.ball(0.27, (x, y, top + 0.1), brass())
            k._solid("c", (x, y, top / 2), (0, 0, 0), [0.24, top / 2])
    k.box((5.1, 0.24, 3.3), (0, 4.08, 2.2), walnut, bevel=0.08, solid=True)
    k.box((4.4, 0.1, 0.9), (0, 3.94, 3.2), cream, bevel=0.04)
    k.ring(0.62, 0.1, (0, 3.9, 3.95), brass(), (PI / 2, 0, 0))
    k.text("z z z", 0.62, (0, 3.87, 3.2), brass(), depth=0.03)
    k.box((5.1, 0.2, 1.2), (0, -4.05, 1.5), walnut, bevel=0.08)

    # Quilt over the sleeping hill of him
    tones = [(0.72, 0.28, 0.24), (0.90, 0.68, 0.30), (0.26, 0.50, 0.52), (0.90, 0.84, 0.70), (0.42, 0.24, 0.42), (0.46, 0.55, 0.34)]
    quilt = [mat(f"weave_quilt{i}", c) for i, c in enumerate(tones)]
    n = 6

    def cover(u: float, v: float):
        x, y = (u - 0.5) * 6.6, -3.85 + v * 5.6
        flat = min(1.0, max(0.0, (2.62 - abs(x)) / 0.12 + 1))
        hill = 1.35 * math.exp(-((x / 1.25) ** 2)) * (0.55 + 0.45 * math.sin(PI * min(1, max(0, (y + 4.2) / 7.4)) ** 0.8))
        knees = 0.35 * math.exp(-(((x - 0.35) / 0.6) ** 2 + ((y + 1.7) / 0.7) ** 2))
        puff = 0.055 * abs(math.sin(u * 10 * PI) * math.sin(v * 9 * PI)) ** 0.5
        z = 1.42 + (hill + knees) * flat + puff
        over = max(0.0, abs(x) - 2.6)
        if over > 0:
            x = math.copysign(2.6 + 0.16 * math.sin(min(1, over / 0.25) * PI / 2) + 0.03 * math.sin(y * 7), x)
            z = 1.40 - over * 1.35 + puff
        return (x, y, z)

    k.surface(cover, 10 * n, 9 * n, quilt, lambda i, j: (i // n * 7 + j // n * 5 + (i // n) * (j // n)) % 6)
    k.box((5.35, 0.75, 0.12), (0, 1.72, 1.50), mat("weave_sheet", (0.92, 0.89, 0.82)), bevel=0.06)
    k.blob([((0, y / 10, 1.9), 0.9) for y in range(-30, 15, 6)], quilt[0], 0.3, solid=True)
    bpy.data.objects.remove(k.objs.pop())  # only its physics shape is wanted, under the quilt

    # Pillows and the man
    pillow = mat("weave_pillow", (0.88, 0.86, 0.84))
    for at, rot in (((-1.05, 3.1, 1.75), (0.5, 0, 0.1)), ((1.05, 3.15, 1.75), (0.5, 0, -0.12)), ((0, 3.2, 2.05), (0.75, 0, 0))):
        k.box((2.5, 1.5, 0.62), at, pillow, rot, 0.27)
    skin = mat("felt_skin", SKIN)
    blush = mat("felt_blush", (0.90, 0.48, 0.42))
    head = (0.0, 2.55, 2.65)

    def at(x: float, y: float, z: float) -> tuple[float, float, float]:
        """A point on the head: y towards the face, z up the forehead; it lies back 35 degrees."""
        c, sn = math.cos(-0.6), math.sin(-0.6)
        fy, fz = -y, z
        return (head[0] + x, head[1] + fy * c - fz * sn, head[2] + fy * sn * -1 * -1 + fz * c)

    tilt = -0.6
    k.blob([(at(0, 0, 0.1), 0.98), (at(0, 0.12, -0.5), 0.80), (at(-0.52, 0.45, -0.32), 0.40), (at(0.52, 0.45, -0.32), 0.40), (at(0, 0.5, -0.82), 0.34), (at(-1.0, -0.05, 0), 0.20), (at(1.0, -0.05, 0), 0.20)], skin, 0.07, solid=True)
    k.blob([(at(0, 0.95, 0.02), 0.20), (at(0, 1.12, -0.16), 0.29), (at(-0.17, 1.0, -0.2), 0.17), (at(0.17, 1.0, -0.2), 0.17)], blush, 0.05)
    lids, whites = [], []
    for x in (-0.37, 0.37):
        whites.append(k.ball(0.235, at(x, 0.76, 0.2), mat("plain_eye", (0.95, 0.93, 0.86), 0.18)))
        iris = k.cyl(0.115, 0.115, 0.05, at(x, 0.975, 0.2), mat("plain_iris", (0.30, 0.46, 0.36), 0.2), (PI / 2 + tilt, 0, 0))
        pupil = k.cyl(0.06, 0.06, 0.06, at(x, 0.985, 0.2), ink(), (PI / 2 + tilt, 0, 0))
        k.moving(f"eye_{'l' if x < 0 else 'r'}", [whites[-1], iris, pupil], at(x, 0.76, 0.2))
        lid = k.ball(0.262, at(x, 0.77, 0.2), blush)
        lash = k.tube([at(x - 0.2, 0.93, 0.13), at(x, 1.03, 0.08), at(x + 0.2, 0.93, 0.13)], 0.02, ink(), 6)
        lids.append(k.moving(f"lid_{'l' if x < 0 else 'r'}", [lid, lash], at(x, 0.77, 0.2)))
        k.tube([at(x - 0.27, 0.86, 0.52), at(x, 0.99, 0.64), at(x + 0.27, 0.86, 0.54)], [0.05, 0.085, 0.05], mat("felt_grey", (0.55, 0.52, 0.5)), 10)
    tache = mat("felt_grey", (0.55, 0.52, 0.5))
    for m in (-1, 1):
        k.tube([at(m * 0.03, 1.02, -0.43), at(m * 0.26, 0.98, -0.48), at(m * 0.5, 0.80, -0.44), at(m * 0.66, 0.68, -0.3)], [0.13, 0.15, 0.1, 0.02], tache, 12)
    k.ball(0.2, at(0, 0.82, -0.62), mat("plain_throat", (0.20, 0.05, 0.07)), (1, 0.5, 1.1), (tilt, 0, 0))
    k.ring(0.2, 0.055, at(0, 0.87, -0.62), blush, (PI / 2 + tilt, 0, 0))
    # Nightcap
    stripes = [mat("felt_capred", (0.70, 0.20, 0.20)), mat("felt_capcream", (0.93, 0.88, 0.76))]
    path = [at(0, -0.05, 0.42), at(0, -0.1, 0.9), at(0.15, -0.2, 1.3), at(0.7, -0.1, 1.55), at(1.4, 0.1, 1.35), at(1.85, 0.3, 0.75)]
    width = [1.04, 0.86, 0.6, 0.42, 0.26, 0.08]
    for i in range(20):
        a, b = i / 20 * 4.999, (i + 1) / 20 * 4.999

        def point(t: float):
            j = min(int(t), 4)
            q = t - j
            p = [path[j][c] * (1 - q) + path[j + 1][c] * q for c in range(3)]
            return p, width[j] * (1 - q) + width[j + 1] * q

        (p0, w0), (p1, w1) = point(a), point(b)
        k.tube([p0, p1], [w0, w1], stripes[i % 2], 28)
    k.ring(1.0, 0.16, at(0, -0.05, 0.42), stripes[1], (tilt, 0, 0))
    k.ball(0.27, at(1.9, 0.35, 0.55), stripes[1])
    for m in (-1, 1):  # hands holding the sheet
        k.blob([((m * 0.95, 1.55, 1.82), 0.24)] + [((m * (0.72 + q * 0.16), 1.45, 1.80), (m * (0.72 + q * 0.16), 1.2, 1.62), 0.085) for q in range(4)], skin, 0.05)

    # Nightstands
    for x in (-4.5, 4.5):
        k.box((1.7, 1.5, 1.5), (x, 4.6, 0.95), walnut, bevel=0.06)
        k.box((1.9, 1.7, 0.12), (x, 4.6, 1.76), walnut, bevel=0.04)
        k.block((1.9, 1.7, 1.82), (x, 4.6, 0.91))
        for z in (0.62, 1.25):
            k.box((1.4, 0.06, 0.5), (x, 3.84, z), cream, bevel=0.03)
            k.ball(0.07, (x, 3.77, z), brass())
        for dx in (-0.7, 0.7):
            k.cyl(0.05, 0.09, 0.2, (x + dx, 4.0, 0.1), walnut)
    k.put(lambda: f.clock(k, 0.78, 11, 0, mat("painted_clockred", (0.75, 0.22, 0.18)), hands=False), (4.5, 4.5, 1.95), -14)
    for m in (-1, 1):
        k.put(lambda m=m: k.lathe([(0, 0.3), (0.18, 0.26), (0.3, 0.1), (0.32, 0), (0.28, 0)], (0, 0, 0), brass()), (4.5 + m * 0.42, 4.5, 3.42), 0, 1, (0, m * 28, 0))
        k.cyl(0.04, 0.06, 0.3, (4.5 + m * 0.5, 4.5, 1.9), brass(), (0, m * -0.4, 0))
    k.mark("clock", (4.5 - 0.02, 4.38, 2.73))
    k.block((1.6, 0.5, 1.8), (4.5, 4.5, 2.7))
    glass = mat("plain_glass", (0.62, 0.80, 0.86), 0.05)
    k.lathe([(0.0, 0.03), (0.3, 0.03), (0.36, 0.95), (0.40, 0.95), (0.34, 0.0), (0, 0)], (-4.1, 4.1, 1.82), glass)
    for z, flip in ((1.98, 1), (2.16, -1)):
        for i in range(9):
            a = PI * (i / 8) + PI
            k.box((0.06, 0.05, 0.1), (-4.1 + math.cos(a) * 0.2, 4.1 + math.sin(a) * 0.2, z + 0.03 * flip), mat("plain_tooth", (0.96, 0.92, 0.80), 0.2), (0, 0, a), 0.015)
    k.put(lambda: f.shaded_lamp(k, 1.1, "bedside", WARM, 5, 0.25, 1.9), (-4.9, 4.9, 1.82))
    k.lamp("calm", (-4.9, 4.7, 3.2), WARM, 130, 0.3)
    k.lamp("mare", (-4.9, 4.7, 3.2), RED, 45, 0.3)

    # Moonlight from two high windows
    for x, y, turn in ((-4.4, 6.97, 0), (-6.97, -4.3, 90)):
        k.put(lambda: f.window(k, 2.0, 2.7, "moon", MOON, 2.2, 0.5), (x, y, 4.9), turn)
        for m in (-1, 1):
            k.put(lambda m=m: (f.curtain(k, 0.9, 3.6, mat("velvet_plum", PLUM), 3, 0.08, 0.35)), (x + (m * 1.25 if turn == 0 else 0.2), y - (0.2 if turn == 0 else m * 1.25), 6.6), turn)
    k.area("calm", (-4.4, 6.8, 5.0), (-1.5, 0.0, 1.0), MOON, 260, (1.9, 2.6))
    k.area("calm", (-6.8, -4.3, 5.0), (-1.5, -1.5, 0.5), MOON, 230, (1.9, 2.6))
    k.area("mare", (-4.4, 6.8, 5.0), (-1.5, 0.0, 1.0), SICK, 90, (1.9, 2.6))
    k.area("mare", (-6.8, -4.3, 5.0), (-1.5, -1.5, 0.5), RED, 120, (1.9, 2.6))
    k.beam("both", (-4.4, 6.7, 5.0), (-1.2, 1.0, 0.8), MOON, 0.12, 1.0)
    k.beam("both", (-6.7, -4.3, 5.0), (-2.0, -2.6, 0.0), MOON, 0.12, 1.0)
    k.lamp("calm", (3.5, -4.5, 6.2), (0.5, 0.6, 1.0), 60, 1.0)

    # Slippers big enough to hide behind, alphabet blocks, lost relatives on the walls
    for x, turn in ((1.2, 14), (2.7, -9)):
        def slipper() -> None:
            wool = mat("felt_slipper", TEAL)
            k.blob([((0, -0.35, 0.28), 0.34), ((0, -0.62, 0.24), 0.30), ((0, 0.1, 0.16), 0.24), ((0, 0.55, 0.14), 0.24)], wool, 0.06, solid=True)
            k.ball(0.16, (0, -0.72, 0.56), mat("felt_capcream", (0.93, 0.88, 0.76)))
        k.put(slipper, (x, -5.35, 0), turn)
    blocks = [("Z", (-3.6, -3.4, 0.36), 20, BRICK), ("Z", (-4.4, -3.0, 0.36), -12, TEAL), ("Z", (-4.0, -3.2, 1.08), 5, MUSTARD)]
    for letter, pos, turn, tone in blocks:
        def cube(letter=letter, tone=tone) -> None:
            k.box((0.72, 0.72, 0.72), (0, 0, 0), mat(f"painted_block{tone[0]}", tone), bevel=0.06, solid=True)
            for q in range(4):
                a = q * PI / 2
                k.text(letter, 0.6, (math.sin(a) * 0.362, -math.cos(a) * 0.362, 0), mat("painted_cream", CREAM), (PI / 2, 0, a), 0.012)
        k.put(cube, pos, turn)
    for x, y, turn, w in ((4.6, 6.96, 0, 1.3), (6.96, 4.6, -90, 1.5), (6.96, -4.4, -90, 1.2), (-6.96, 4.4, 90, 1.4), (4.5, -6.96, 180, 1.5), (-4.5, -6.96, 180, 1.2)):
        k.put(lambda w=w: f.portrait(k, w, w * 1.3, (0.86, 0.66, 0.55)), (x, y, 2.9), turn)
    for pos in ((-5.8, 1.5, 0.3), (5.6, 1.4, 0.3), (5.2, -5.0, 0.3), (-5.4, -5.6, 0.3), (0, -5.6, 0.3)):
        k.spawn(pos, "medium")


def kitchen(k: Kit) -> None:
    """Mother's kitchen, upside down. The floor is a ceiling and dinner is stuck overhead."""
    teal = mat("painted_teal", (0.36, 0.62, 0.58))
    cream = mat("painted_cream", CREAM)
    k.shell(mat("plaster_mint", (0.72, 0.84, 0.70)), mat("plaster_ceiling", (0.90, 0.86, 0.76)), mat("lino_floor"), cream, lower=None)
    h = k.h

    def upside() -> None:
        # Tiled band, cupboards and stove along the walls, built the right way up and then flipped.
        for turn in range(4):
            def wall(turn=turn) -> None:
                for m in (-1, 1):
                    k.box((5.6, 0.05, 1.5), (m * 4.05, 6.97, 0.75), mat("tiles_cream", (0.95, 0.90, 0.78)), bevel=0)
            k.put(wall, (0, 0, 0), turn * 90)

        def counter(count: int, sink=False) -> None:
            w = count * 0.85
            k.box((w, 0.8, 0.95), (0, 0, 0.52), teal, bevel=0.03)
            k.box((w + 0.08, 0.92, 0.09), (0, -0.03, 1.04), mat("boards_worktop", (0.95, 0.85, 0.7)), bevel=0.025)
            k.block((w, 0.85, 1.08), (0, 0, 0.54))
            for i in range(count):
                x = (i - (count - 1) / 2) * 0.85
                k.box((0.75, 0.05, 0.62), (x, -0.42, 0.42), cream, bevel=0.03)
                k.box((0.75, 0.05, 0.17), (x, -0.42, 0.88), cream, bevel=0.03)
                k.ball(0.035, (x + 0.27, -0.47, 0.6), brass(), segments=14)
                k.ball(0.035, (x, -0.47, 0.88), brass(), segments=14)

        k.put(lambda: counter(5), (4.45, 6.5, 0), 0)
        k.put(lambda: counter(5), (-6.5, -4.45, 0), 90)

        def fridge() -> None:
            body = mat("painted_fridge", (0.86, 0.42, 0.34))
            k.box((1.3, 1.1, 2.9), (0, 0, 1.5), body, bevel=0.16, solid=True)
            k.box((1.2, 0.08, 1.85), (0, -0.56, 1.05), body, bevel=0.05)
            k.box((1.2, 0.08, 0.8), (0, -0.56, 2.45), body, bevel=0.05)
            k.box((0.07, 0.1, 0.6), (-0.45, -0.65, 1.55), brass(), bevel=0.03)
            k.text("COLD", 0.2, (0.1, -0.605, 2.5), brass(), depth=0.01)
        k.put(fridge, (-4.0, 6.35, 0), 0)

        def stove() -> None:
            white = mat("painted_enamel", (0.93, 0.92, 0.88))
            k.box((1.3, 1.0, 1.05), (0, 0, 0.55), white, bevel=0.06, solid=True)
            k.box((0.95, 0.06, 0.55), (0, -0.51, 0.45), iron(), bevel=0.04)
            k.box((0.72, 0.04, 0.32), (0, -0.55, 0.45), k.glow("oven", (1.0, 0.42, 0.12), 4, 9), bevel=0.02)
            for x in (-0.3, 0.3):
                for y in (-0.22, 0.22):
                    k.ring(0.17, 0.022, (x, y, 1.09), iron())
                k.cyl(0.05, 0.05, 0.05, (x, -0.53, 0.93), ink(), (PI / 2, 0, 0), segments=16)
            k.lathe([(0, 0), (0.24, 0), (0.27, 0.32), (0.29, 0.33), (0.255, 0.02), (0, 0.02)], (-0.3, 0.2, 1.1), brass())
        k.put(stove, (6.4, -4.4, 0), -90)

        # The table, laid for a family of four
        k.cyl(1.5, 1.5, 0.1, (0, 0, 1.02), mat("boards_worktop", (0.95, 0.85, 0.7)), segments=48)
        k.lathe([(0, 0), (0.7, 0), (0.62, 0.08), (0.16, 0.2), (0.12, 0.6), (0.24, 0.97), (0, 0.97)], (0, 0, 0), teal)
        for i in range(4):
            a = i * 90 + 45
            r = math.radians(a)
            k.put(lambda: f.chair(k, (0.80, 0.33, 0.24), "red"), (math.sin(r) * 1.9, math.cos(r) * 1.9, 0), -a, 1.15)
            k.lathe([(0, 0), (0.16, 0), (0.27, 0.05), (0.26, 0.06), (0.15, 0.02), (0, 0.02)], (math.sin(r) * 1.05, math.cos(r) * 1.05, 1.07), mat("plain_china", (0.92, 0.93, 0.95), 0.2))
            k.ball(0.09, (math.sin(r) * 1.05, math.cos(r) * 1.05, 1.13), mat("felt_peas", (0.45, 0.62, 0.25)), (1.3, 1.1, 0.7), segments=14)
        for x, z, turn in ((3.6, 2.4, 0), (5.4, 2.5, 0)):
            def shelf() -> None:
                k.box((1.5, 0.45, 0.9), (0, -0.2, 0), teal, bevel=0.03)
                for m in (-1, 1):
                    k.box((0.68, 0.04, 0.78), (m * 0.36, -0.44, 0), cream, bevel=0.03)
            k.put(shelf, (x, 6.95, z), turn)

    k.put(upside, (0, 0, h), 0, 1, (180, 0, 0))

    # What stands on the ceiling: the lamp, a cobweb of cracks, and everything that fell
    k.lathe([(0, 0), (0.3, 0), (0.24, 0.08), (0.02, 0.12), (0.02, 1.5), (0, 1.5)], (0, 0, 0), brass())
    k.lathe([(0.62, 0.42), (0.2, 0), (0.19, 0), (0.6, 0.42)], (0, 0, 1.45), k.glow("pendant", (1.0, 0.80, 0.48), 5, 0.3))
    k.ball(0.13, (0, 0, 1.66), k.glow("bulb", (1.0, 0.85, 0.6), 22, 1.2))
    k._solid("c", (0, 0, 0.9), (0, 0, 0), [0.24, 0.9])
    k.lamp("calm", (0, 0, 2.0), (1.0, 0.78, 0.48), 300, 0.18)
    k.lamp("mare", (0, 0, 2.0), SICK, 45, 0.18)
    k.spot("both", (6.0, 4.4, h - 0.6), (3.2, 3.0, 0), (1.0, 0.45, 0.15), 120, 60, 0.2, beam=False)
    k.lamp("mare", (5.3, 4.4, h - 0.7), RED, 90, 0.2)
    k.lamp("calm", (-5.5, -5.5, h - 1.2), (0.55, 0.75, 1.0), 60, 0.8)
    china = mat("plain_china", (0.92, 0.93, 0.95), 0.2)
    for i in range(26):
        x, y = k.rand.uniform(-5.5, 5.5), k.rand.uniform(-5.5, 5.5)
        if abs(x) < 1.4 or abs(y) < 1.4:
            continue
        if i % 3:
            k.box((k.rand.uniform(0.08, 0.22), k.rand.uniform(0.05, 0.16), 0.02), (x, y, 0.02), china, (k.rand.uniform(-0.3, 0.3), 0.2, k.rand.uniform(0, 3)), 0.006)
        else:
            k.lathe([(0, 0), (0.16, 0), (0.27, 0.05), (0.26, 0.06), (0.15, 0.02), (0, 0.02)], (x, y, 0.05), china, (k.rand.uniform(-0.3, 0.3), 0.3, 0))
    for x, y, r in ((-3.4, 3.0, 0.4), (3.2, -3.2, 0.46), (-2.6, -4.8, 0.34)):
        k.lathe([(0, 0), (r * 0.8, 0), (r, r * 0.8), (r * 1.07, r * 0.82), (r * 0.84, -0.02), (0, -0.02)], (x, y, r * 0.75), mat("metal_pan", (0.66, 0.40, 0.28), 0.3, 1.0), (1.9, 0.3, x))
        k.cyl(0.035, 0.05, 0.8, (x + r * 1.4, y + 0.1, 0.3), iron(), (0, 1.35, 0.1), segments=12)
        k.block((r * 2, r * 1.2, r * 1.6), (x, y, r * 0.8))
    for x, y in ((4.8, 1.9), (-4.6, -1.9)):
        def crate() -> None:
            wood = mat("boards_crate", (1.0, 0.86, 0.62))
            for z in (0.12, 0.4, 0.68):
                for q in range(4):
                    a = q * PI / 2
                    k.box((1.0, 0.05, 0.2), (math.sin(a) * 0.48, -math.cos(a) * 0.48, z), wood, (0, 0, a), 0.015)
            k.box((0.95, 0.95, 0.05), (0, 0, 0.05), wood)
            k.block((1.0, 1.0, 0.8), (0, 0, 0.4))
            for q in range(7):
                k.ball(0.17, (k.rand.uniform(-0.28, 0.28), k.rand.uniform(-0.28, 0.28), 0.66 + 0.05 * (q % 3)), mat("felt_onion", (0.86, 0.60, 0.30)), segments=16)
        k.put(crate, (x, y, 0), x * 7)
    for pos, size in (((-4.8, 4.6, 0.4), "large"), ((4.6, 4.6, 0.4), "medium"), ((-5.0, -4.8, 0.4), "medium"), ((4.6, -4.8, 0.4), "large"), ((2.2, 2.0, 0.4), "small"), ((-2.0, 1.8, 0.4), "small")):
        k.spawn(pos, size)


def classroom(k: Kit) -> None:
    """The exam he never revised for. Everybody is waiting for him to start."""
    green = mat("painted_school", (0.40, 0.52, 0.38))
    k.shell(mat("plaster_school", (0.84, 0.78, 0.60)), mat("boards_floor"), mat("plaster_dim", (0.72, 0.70, 0.62)), mat("painted_brown", (0.42, 0.28, 0.2)), lower=green, rail=1.35)
    wood = mat("boards_desk", (1.0, 0.80, 0.55))
    tones = [(0.34, 0.38, 0.55), (0.55, 0.25, 0.25), (0.30, 0.45, 0.36), (0.52, 0.42, 0.24)]

    def desk() -> None:
        k.box((0.95, 0.6, 0.06), (0, 0, 0.78), wood, (0.08, 0, 0), 0.02)
        k.box((0.85, 0.5, 0.16), (0, 0.02, 0.68), wood, bevel=0.02)
        for x in (-0.4, 0.4):
            k.box((0.05, 0.5, 0.05), (x, 0, 0.03), iron())
            k.tube([(x, -0.18, 0.04), (x, 0.02, 0.35), (x, 0.18, 0.62)], 0.022, iron(), 8)
        k.box((0.3, 0.4, 0.012), (0.05, -0.02, 0.825), mat("paper_exam", (0.97, 0.95, 0.88)), (0.08, 0, k.rand.uniform(-0.2, 0.2)), 0.002)
        k.cyl(0.012, 0.012, 0.22, (0.3, 0, 0.84), mat("painted_pencil", MUSTARD), (PI / 2, 0, 0.5), segments=6)
        k.block((0.95, 0.6, 0.82), (0, 0, 0.41))

    n = 0
    for col, x in enumerate((-4.9, -3.1, 3.1, 4.9)):
        for row, y in enumerate((-4.6, -2.7, 2.2)):
            k.put(desk, (x, y + 0.55, 0), k.rand.uniform(-5, 5) + 180)
            k.put(lambda: f.chair(k, (0.62, 0.42, 0.24), "pine"), (x, y - 0.25, 0), 180, 1.0)
            if (col, row) in ((1, 1), (2, 2)):
                continue  # two empty seats, one of them his
            parts: list = []

            def pupil() -> None:
                parts.append(f.puppet(k, tones[n % 4], (0.88, 0.76, 0.62), f"pupil{n % 4}", True, n % 3 == 0))

            before = len(k.objs)
            k.put(pupil, (x, y - 0.22, 0), 180)
            head, neck = parts[0]
            assert before < len(k.objs)
            k.moving(f"head_{n}", head, (x, y - 0.22, neck[2]))
            n += 1

    # Blackboard wall, and a teacher's desk for somebody four metres tall
    k.box((4.9, 0.12, 2.3), (-4.25, 6.93, 2.75), mat("painted_brown", (0.42, 0.28, 0.2)), bevel=0.04)
    k.box((4.6, 0.14, 2.0), (-4.25, 6.92, 2.75), mat("slate_board", (0.26, 0.36, 0.31)), bevel=0.01)
    chalk = k.glow("chalk", (0.96, 0.96, 0.90), 0.22, 0.05)
    for words, size, x, z in (("YOU ARE LATE", 0.46, -4.25, 3.35), ("and you forgot", 0.26, -4.7, 2.85), ("your trousers", 0.26, -3.9, 2.5), ("again", 0.2, -2.6, 2.15)):
        k.text(words, size, (x, 6.84, z), chalk, (PI / 2, 0.02, 0), 0.002, 0.02)

    def teacher() -> None:
        dark = mat("painted_brown", (0.42, 0.28, 0.2))
        k.box((3.2, 1.3, 0.14), (0, 0, 1.75), dark, bevel=0.05)
        for x in (-1.2, 1.2):
            k.box((0.7, 1.1, 1.7), (x, 0, 0.85), dark, bevel=0.04, solid=True)
            for z in (0.4, 0.9, 1.4):
                k.box((0.56, 0.05, 0.4), (x, -0.57, z), wood, bevel=0.03)
                k.ball(0.05, (x, -0.63, z), brass(), segments=14)
        k.block((3.2, 1.3, 0.14), (0, 0, 1.75))
        k.put(lambda: f.books(k, 7), (-1.0, 0, 1.82), 10, 1.5)
        k.lathe([(0, 0), (0.22, 0), (0.05, 0.08), (0.04, 0.3), (0, 0.3)], (0.9, 0, 1.82), brass())
        k.ball(0.4, (0.9, 0, 2.5), mat("painted_globe", (0.26, 0.50, 0.62)))
        k.ring(0.44, 0.025, (0.9, 0, 2.5), brass(), (PI / 2, 0.4, 0))
        k.blob([((0.62, -0.2, 2.62), 0.12), ((0.72, -0.24, 2.45), 0.14), ((1.05, -0.3, 2.62), 0.13), ((0.95, -0.34, 2.36), 0.09)], mat("felt_land", (0.55, 0.60, 0.30)), 0.05)
        k.ball(0.14, (0.1, -0.3, 1.95), mat("plain_apple", (0.72, 0.12, 0.10), 0.25))
    k.put(teacher, (4.2, 5.2, 0), -12)

    for x, y, turn, r, hr, mn, z in ((4.4, 6.93, 0, 0.62, 9, 0, 3.3), (6.93, 4.2, -90, 0.4, 3, 41, 3.6), (6.93, 5.6, -90, 0.3, 8, 12, 2.9), (6.93, -3.4, -90, 0.5, 6, 50, 3.4), (-6.93, 5.2, 90, 0.36, 1, 25, 3.5), (-6.93, 4.0, 90, 0.5, 10, 5, 3.0)):
        k.put(lambda r=r, hr=hr, mn=mn: f.clock(k, r, hr, mn, mat("painted_brown", (0.42, 0.28, 0.2))), (x, y, z), turn)
    for y in (-5.4, -3.2):
        k.put(lambda: f.window(k, 1.6, 2.3, "dusk", (1.0, 0.60, 0.32), 3.2, 0.35), (-6.97, y, 3.2), 90)
    k.area("calm", (-6.8, -4.3, 3.4), (1, -1.0, 0), (1.0, 0.58, 0.30), 420, (3.6, 2.2))
    k.area("mare", (-6.8, -4.3, 3.4), (1, -1.0, 0), (0.5, 0.2, 0.5), 60, (3.6, 2.2))
    k.beam("calm", (-6.6, -5.4, 3.4), (-2.5, -4.0, 0), (1.0, 0.62, 0.35), 0.1, 0.8)
    k.beam("calm", (-6.6, -3.2, 3.4), (-2.5, -1.8, 0), (1.0, 0.62, 0.35), 0.1, 0.8)
    for x, y in ((-3.2, 3.2), (3.2, 3.2), (3.2, -3.2)):
        k.cyl(0.012, 0.012, 1.0, (x, y, k.h - 0.5), iron(), segments=8)
        k.lathe([(0.42, 0), (0.12, 0.2), (0.05, 0.24), (0.05, 0.22), (0.4, 0)], (x, y, k.h - 1.2), mat("painted_school", (0.40, 0.52, 0.38)))
        k.ball(0.11, (x, y, k.h - 1.14), k.glow("lamp", (1.0, 0.86, 0.62), 14, 0.5))
        k.spot("calm", (x, y, k.h - 1.2), (x, y, 0), (1.0, 0.84, 0.6), 170, 120, 0.12, beam=False)
    k.spot("mare", (4.0, 3.2, k.h - 0.3), (3.1, 1.6, 0.6), RED, 520, 36, 0.05)

    def dunce() -> None:
        k.cyl(0.26, 0.26, 0.06, (0, 0, 0.8), wood)
        for i in range(3):
            a = i * 2.094
            k.cyl(0.03, 0.025, 0.8, (math.cos(a) * 0.2, math.sin(a) * 0.2, 0.4), wood, (math.sin(a) * 0.12, -math.cos(a) * 0.12, 0), segments=10)
        k.cyl(0.2, 0.01, 0.62, (0, 0, 1.14), mat("paper_exam", (0.97, 0.95, 0.88)))
        k.text("D", 0.22, (0, -0.135, 1.05), ink(), (PI / 2 - 0.3, 0, 0))
        k._solid("c", (0, 0, 0.45), (0, 0, 0), [0.28, 0.45])
    k.put(dunce, (-5.9, 5.8, 0), 40)
    k.put(lambda: f.books(k, 8, 2), (6.2, -5.9, 0), 20, 1.3)
    k.put(lambda: f.books(k, 5, 4), (5.5, -6.2, 0), -30, 1.2)
    for pos, size in (((-4.4, 5.0, 0.4), "large"), ((5.9, 2.6, 0.4), "medium"), ((-4.0, 0.9, 0.4), "medium"), ((1.9, -5.8, 0.4), "medium"), ((-1.9, -5.7, 0.4), "small"), ((1.9, 4.0, 0.4), "small")):
        k.spawn(pos, size)


def bathroom(k: Kit) -> None:
    """Bath night. The taps were never turned off."""
    aqua = mat("tiles_aqua", (0.55, 0.80, 0.78))
    white = mat("plain_enamel", (0.94, 0.93, 0.89), 0.14)
    k.shell(mat("plaster_damp", (0.62, 0.72, 0.68)), mat("tiles_floor", (0.72, 0.80, 0.74)), mat("plaster_damp", (0.62, 0.72, 0.68)), mat("painted_cream", CREAM), lower=aqua, rail=2.6)
    k.mark("water", (0, 0, 0.32))

    # A bath for a giant, full to the brim
    def tub() -> None:
        prof = [(1.0, 0.25), (1.35, 0.4), (1.62, 0.9), (1.72, 1.75), (1.86, 1.86), (1.92, 1.78), (1.80, 1.66), (1.72, 0.95), (1.45, 0.3), (1.0, 0.12)]

        def wall(u: float, v: float):
            j = min(int(v * 9), 8)
            q = v * 9 - j
            r = prof[j][0] * (1 - q) + prof[j + 1][0] * q
            z = prof[j][1] * (1 - q) + prof[j + 1][1] * q
            a = u * 2 * PI
            return (math.cos(a) * r * 1.0 + 1.05 * math.tanh(math.cos(a) * 2.2), math.sin(a) * r * 0.86, z)
        k.surface(lambda u, v: wall(1 - u, v), 72, 27, [white])
        k.box((3.0, 1.9, 0.12), (0, 0, 0.2), white, bevel=0.05)
        for x in (-1.5, 1.5):
            for y in (-0.95, 0.95):
                k.blob([((x, y, 0.36), 0.16), ((x * 1.08, y * 1.14, 0.14), 0.13), ((x * 1.16, y * 1.25, 0.06), 0.08)], brass(), 0.05)
        k.block((4.9, 2.9, 1.7), (0, 0, 0.95))
        k.tube([(-2.5, 0.3, 0.3), (-3.05, 0.3, 0.3), (-3.05, 0.3, 2.7), (-2.6, 0.3, 2.95), (-2.1, 0.3, 2.75), (-2.05, 0.3, 2.5)], 0.1, brass(), 16)
        for y in (-0.15, 0.75):
            k.tube([(-3.05, 0.3, 2.3), (-2.95, y, 2.3), (-2.8, y, 2.3)], 0.06, brass(), 12)
            for q in range(4):
                k.ball(0.07, (-2.78, y + math.cos(q * PI / 2) * 0.16, 2.3 + math.sin(q * PI / 2) * 0.16), white, segments=14)
            k.cyl(0.05, 0.05, 0.3, (-2.78, y, 2.3), brass(), (PI / 2, 0, 0), segments=12)
        # Foam
        for i in range(60):
            a, r = k.rand.uniform(0, 6.28), k.rand.uniform(0, 1) ** 0.5
            size = k.rand.uniform(0.1, 0.32)
            k.ball(size, (math.cos(a) * r * 2.1, math.sin(a) * r * 1.05, 1.72 + size * 0.25), mat("plain_foam", (0.95, 0.96, 0.98), 0.35), segments=14)
    k.put(tub, (3.9, 3.9, 0), 45, 0.95)

    # The toilet, which has a crown because of course it does
    def toilet() -> None:
        k.lathe([(0, 0), (0.5, 0), (0.48, 0.12), (0.34, 0.4), (0.42, 0.75), (0.68, 1.05), (0.74, 1.12), (0.6, 1.14), (0.48, 0.95), (0, 0.8)], (0, 0, 0), white)
        k.ring(0.6, 0.09, (0, 0, 1.17), mat("boards_seat", (0.9, 0.65, 0.5)))
        k.box((1.4, 0.55, 1.2), (0, 0.95, 1.75), white, bevel=0.12, solid=True)
        k.box((1.5, 0.65, 0.12), (0, 0.95, 2.4), white, bevel=0.05)
        k.tube([(0.72, 0.95, 2.1), (0.95, 0.9, 2.1), (0.98, 0.85, 1.3)], 0.02, brass(), 8)
        k.ball(0.09, (0.98, 0.85, 1.24), white, segments=16)
        k._solid("c", (0, 0, 0.58), (0, 0, 0), [0.68, 0.58])
    k.put(toilet, (-5.6, 5.2, 0), 28)

    # Basin and a mirror that shows nobody
    def basin() -> None:
        k.lathe([(0, 0), (0.34, 0), (0.2, 0.15), (0.15, 0.6), (0.2, 0.98), (0.6, 1.25), (0.72, 1.4), (0.66, 1.42), (0.5, 1.28), (0, 1.12)], (0, 0, 0), white)
        k.tube([(0, 0.55, 1.35), (0, 0.55, 1.75), (0, 0.3, 1.85), (0, 0.18, 1.7)], 0.05, brass(), 12)
        k._solid("c", (0, 0, 0.7), (0, 0, 0), [0.6, 0.7])
        k.box((1.5, 0.06, 1.9), (0, 0.86, 3.0), mat("metal_mirror", (0.75, 0.85, 0.85), 0.06, 1.0), bevel=0.02)
        for x in (-0.8, 0.8):
            k.box((0.12, 0.12, 2.1), (x, 0.84, 3.0), brass(), bevel=0.04)
        for z in (2.0, 4.0):
            k.box((1.72, 0.12, 0.12), (0, 0.84, z), brass(), bevel=0.04)
        for x in (-1.1, 1.1):
            k.ball(0.16, (x, 0.75, 3.3), k.glow("globe", (1.0, 0.88, 0.70), 9, 0.4))
            k.tube([(x, 0.95, 3.0), (x, 0.8, 3.02), (x, 0.76, 3.16)], 0.03, brass(), 8)
    k.put(basin, (-4.4, -5.95, 0), 180)
    k.lamp("calm", (-5.5, -5.7, 3.3), (1.0, 0.84, 0.62), 110, 0.16)
    k.lamp("calm", (-3.3, -5.7, 3.3), (1.0, 0.84, 0.62), 110, 0.16)
    k.lamp("mare", (-4.4, -5.6, 3.3), SICK, 60, 0.16)

    f.pipe(k, [(6.85, -6.7, 0.3), (6.85, -6.7, 3.6), (6.85, -2.2, 3.6), (6.85, -2.2, 5.2), (6.85, 6.7, 5.2)], 0.09)
    f.pipe(k, [(-6.85, -6.8, 4.4), (-6.85, 2.6, 4.4), (-6.85, 2.6, 5.4), (-6.85, 6.7, 5.4)], 0.12, mat("metal_iron", (0.24, 0.24, 0.27), 0.5, 0.8))
    f.pipe(k, [(-6.7, 6.85, 4.0), (1.9, 6.85, 4.0), (1.9, 6.85, 3.6), (6.7, 6.85, 3.6)], 0.07)
    for y in (-5.6, -3.4):
        k.put(lambda: f.window(k, 1.5, 1.9, "moon", MOON, 2.4, 0.4), (6.97, y, 4.55 if y < -5 else 4.55), -90)
    k.area("calm", (6.7, -4.5, 4.5), (1.0, -2.5, 0), MOON, 330, (3.4, 1.8))
    k.area("mare", (6.7, -4.5, 4.5), (1.0, -2.5, 0), RED, 150, (3.4, 1.8))
    k.beam("both", (6.6, -4.5, 4.5), (3.0, -3.0, 0.3), MOON, 0.12, 1.1)
    k.lamp("calm", (3.9, 3.9, 4.6), (0.55, 0.85, 0.9), 120, 0.6)
    k.lamp("mare", (3.9, 3.9, 3.2), (0.3, 0.9, 0.5), 70, 0.6)

    def duck() -> None:
        yellow = mat("plain_duck", (0.98, 0.76, 0.14), 0.3)
        parts = [
            k.blob([((0, 0.1, 0.42), 0.62), ((0, 0.65, 0.62), 0.3), ((0, 0.95, 0.82), 0.12), ((0, -0.2, 0.55), 0.55)], yellow, 0.07),
            k.ball(0.46, (0, -0.4, 1.35), yellow),
            k.blob([((-0.12, -0.88, 1.27), 0.13), ((0.12, -0.88, 1.27), 0.13), ((0, -0.98, 1.27), 0.13)], mat("plain_beak", (0.93, 0.42, 0.10), 0.3), 0.04),
        ]
        for m in (-1, 1):
            parts.append(k.ball(0.075, (m * 0.2, -0.78, 1.5), ink(), segments=16))
            parts.append(k.blob([((m * 0.6, 0.1, 0.55), 0.2), ((m * 0.62, 0.4, 0.6), 0.14)], yellow, 0.05))
        k.moving("duck", parts, (0, 0, 0.3))
    duck()
    for pos, size in (((-2.6, 3.4, 0.5), "medium"), ((-5.3, -2.4, 0.5), "medium"), ((5.4, -5.2, 0.5), "large"), ((2.4, -5.0, 0.5), "small"), ((-2.4, -3.0, 0.5), "large"), ((1.9, 1.9, 0.5), "small")):
        k.spawn(pos, size)


def stage(k: Kit) -> None:
    """The speech. The whole town came, and they are all made of cardboard."""
    red = mat("velvet_red", (0.80, 0.13, 0.13))
    k.shell(mat("plaster_theatre", (0.42, 0.16, 0.18)), mat("carpet_floor", (0.8, 0.7, 0.8)), mat("plaster_theatre2", (0.30, 0.14, 0.20)), mat("metal_gilt", (0.90, 0.66, 0.30), 0.35, 1.0))
    h = k.h
    for turn in range(4):
        for m in (-1, 1):
            k.put(lambda: f.curtain(k, 5.2, h - 1.0, red, 9, 0.16), (0, 0, 0), 0)
            count = 1
            r = turn * PI / 2
            x, y = m * 4.2, 6.6
            from mathutils import Matrix

            move = Matrix.Rotation(r, 4, "Z") @ Matrix.Translation((x, y, h - 0.5))
            for obj in k.objs[-count:]:
                obj.matrix_world = move @ obj.matrix_world

            def swag() -> None:
                k.surface(lambda u, v: ((u - 0.5) * 6.8, -0.12 - 0.1 * abs(math.sin(u * 4 * PI)) + 0.05 * math.sin(v * 20), -v * (0.35 + 0.75 * abs(math.sin(u * 4 * PI)))), 48, 8, [red], flip=True)
                k.tube([((i / 24 - 0.5) * 6.8, -0.2, -(0.35 + 0.75 * abs(math.sin(i / 24 * 4 * PI)))) for i in range(25)], 0.035, mat("metal_gilt", (0.90, 0.66, 0.30), 0.35, 1.0), 8)
            before = len(k.objs)
            swag()
            move = Matrix.Rotation(r, 4, "Z") @ Matrix.Translation((m * 3.5, 6.75, h - 0.3))
            for obj in k.objs[before:]:
                obj.matrix_world = move @ obj.matrix_world

    # A round stage with footlights and one microphone
    boards = mat("boards_stage", (1.0, 0.85, 0.65))
    k.cyl(2.3, 2.3, 0.4, (0, 0, 0.2), mat("painted_black", (0.13, 0.11, 0.13)), solid=True, segments=64)
    k.cyl(2.25, 2.25, 0.06, (0, 0, 0.41), boards, segments=64)
    k.ring(2.3, 0.07, (0, 0, 0.4), mat("metal_gilt", (0.90, 0.66, 0.30), 0.35, 1.0))
    for i in range(24):
        a = i / 24 * 2 * PI
        k.ball(0.075, (math.cos(a) * 2.38, math.sin(a) * 2.38, 0.3), k.glow("foot", (1.0, 0.76, 0.40), 16, 1.5), segments=14)
    k.cyl(0.24, 0.24, 0.05, (0, 0, 0.46), iron())
    k.cyl(0.02, 0.02, 1.35, (0, 0, 1.1), iron(), segments=10)
    k.cyl(0.05, 0.075, 0.2, (0, -0.02, 1.85), iron(), (0.4, 0, 0))
    k._solid("c", (0, 0, 1.0), (0, 0, 0), [0.12, 0.9])
    k.lamp("calm", (0, 0, 0.9), (1.0, 0.70, 0.36), 260, 0.8)
    k.spot("both", (2.4, -2.4, h - 0.4), (0, 0, 0.4), (1.0, 0.94, 0.82), 1500, 34, 0.06)
    k.spot("mare", (-2.4, 2.4, h - 0.4), (0, 0, 0.4), RED, 900, 30, 0.06)
    for turn in range(4):
        r = turn * PI / 2 + PI / 4
        k.lamp("calm", (math.cos(r) * 7.2, math.sin(r) * 7.2, 3.0), (1.0, 0.55, 0.30), 190, 0.3)
        k.lamp("mare", (math.cos(r) * 7.2, math.sin(r) * 7.2, 1.0), RED, 60, 0.3)

    # The audience: flat people on sticks, in tiers, all turned to the middle
    tones = [(0.62, 0.52, 0.42), (0.40, 0.44, 0.52), (0.62, 0.34, 0.28), (0.36, 0.46, 0.38), (0.68, 0.56, 0.30)]
    faces = mat("paper_facecard", (0.92, 0.80, 0.64))
    n = 0
    for corner in range(4):
        def tier() -> None:
            nonlocal n
            for row in range(2):
                d = 4.75 + row * 1.25
                z = row * 0.45
                if row:
                    k.box((3.6, 1.2, 0.45), (0, d + 0.1, 0.225), mat("carpet_floor", (0.8, 0.7, 0.8)), bevel=0.03, solid=True)
                seats = 4 - row
                for i in range(seats):
                    x = (i - (seats - 1) / 2) * 0.88
                    c = n % 5
                    n += 1

                    def seat() -> None:
                        k.box((0.72, 0.6, 0.16), (0, 0, 0.42), red, bevel=0.06)
                        k.box((0.72, 0.14, 0.85), (0, 0.3, 0.75), red, (-0.1, 0, 0), 0.06)
                        for m in (-1, 1):
                            k.box((0.09, 0.6, 0.62), (m * 0.39, 0, 0.31), mat("painted_black", (0.13, 0.11, 0.13)), bevel=0.03)
                        k.block((0.8, 0.7, 1.0), (0, 0.05, 0.5))

                    def person() -> None:
                        card = mat(f"card_body{c}", tones[c])
                        hgt = k.rand.uniform(-0.06, 0.1)
                        k.box((0.56, 0.03, 0.6), (0, 0, 0.8 + hgt), card, bevel=0.012)
                        k.cyl(0.24, 0.24, 0.03, (0, 0, 1.3 + hgt), faces, (PI / 2, 0, 0), segments=32)
                        for m in (-1, 1):
                            k.cyl(0.05, 0.05, 0.02, (m * 0.09, -0.02, 1.34 + hgt), ink(), (PI / 2, 0, 0), segments=16)
                            k.cyl(0.016, 0.016, 0.02, (m * 0.09 + 0.012, -0.034, 1.36 + hgt), faces, (PI / 2, 0, 0), segments=10)
                        if n % 3 == 0:
                            k.ring(0.055, 0.016, (0, -0.02, 1.2 + hgt), ink(), (PI / 2, 0, 0))
                        else:
                            k.tube([(-0.08, -0.02, 1.2 + hgt), (0, -0.02, 1.17 + hgt), (0.08, -0.02, 1.2 + hgt)], 0.012, ink(), 6)
                        if n % 4 == 1:
                            k.box((0.42, 0.03, 0.04), (0, -0.005, 1.5 + hgt), card, bevel=0.008)
                            k.box((0.26, 0.03, 0.2), (0, -0.005, 1.6 + hgt), card, bevel=0.008)
                    k.put(seat, (x, d, z))
                    start = len(k.objs)
                    k.put(person, (x, d - 0.02, z), k.rand.uniform(-6, 6))
                    if n % 2:
                        s_objs = k.objs[start:]
                        audience.append((s_objs, (x, d - 0.02, z + 0.45), corner))
        audience: list = []
        k.put(tier, (0, 0, 0), corner * 90 + 45)
        from mathutils import Matrix, Vector
        for i, (objs, at, c) in enumerate(audience):
            p = Matrix.Rotation(math.radians(c * 90 + 45), 4, "Z") @ Vector(at)
            k.moving(f"person_{c}{i}", objs, tuple(p))
    for pos, size in (((-3.2, 0.8, 0.4), "medium"), ((3.2, -0.9, 0.4), "medium"), ((0.9, 3.3, 0.4), "large"), ((-0.9, -3.4, 0.4), "large"), ((0.9, 0.9, 0.9), "small"), ((-0.9, 0.7, 0.9), "small")):
        k.spawn(pos, size)


def dentist(k: Kit) -> None:
    """The dentist's, which is inside the mouth. Convenient for everybody."""
    gum = mat("gum_wall", (0.98, 0.80, 0.80))
    k.shell(gum, mat("gum_floor", (0.90, 0.66, 0.68)), mat("gum_wall", (0.98, 0.80, 0.80)), mat("gum_lip", (0.86, 0.52, 0.54)), skirting=0.2)
    h = k.h
    tooth = mat("plain_tooth", (0.95, 0.90, 0.76), 0.2)
    bad = mat("plain_badtooth", (0.62, 0.50, 0.26), 0.35)

    def molar(m) -> None:
        k.blob([((-0.17, -0.12, 0.62), 0.2), ((0.17, -0.12, 0.62), 0.2), ((-0.17, 0.14, 0.64), 0.2), ((0.17, 0.14, 0.62), 0.2), ((0, 0, 0.35), 0.3), ((0, 0, 0.1), 0.26)], m, 0.06, solid=True)

    def fang(m) -> None:
        k.blob([((0, 0, 0.1), 0.26), ((0, 0, 0.45), 0.2), ((0, -0.02, 0.8), 0.1), ((0, -0.03, 1.0), 0.05)], m, 0.05, solid=True)

    for turn in range(4):
        def row(turn=turn) -> None:
            for m in (-1, 1):
                for i in range(6):
                    x = m * (1.95 + i * 0.86)
                    which = bad if (turn * 12 + i * 5 + m) % 11 == 0 else tooth
                    make = fang if i == 0 else molar
                    size = k.rand.uniform(0.95, 1.2)
                    k.ball(0.5, (x, 6.55, 0.05), mat("gum_lip", (0.86, 0.52, 0.54)), (0.95, 0.9, 0.55), segments=16)
                    k.put(lambda: make(which), (x, 6.5, 0.12), k.rand.uniform(-9, 9), size)
                    if (i + turn) % 5 != 3:
                        k.ball(0.5, (x, 6.55, h - 0.05), mat("gum_lip", (0.86, 0.52, 0.54)), (0.95, 0.9, 0.55), segments=16)
                        k.put(lambda: make(which), (x, 6.5, h - 0.12), 0, size * 1.1, (180, 0, 0))
        k.put(row, (0, 0, 0), turn * 90)

    # Tongue for a carpet
    def tongue(u: float, v: float):
        x, y = (u - 0.5) * 3.4, -6.6 + v * 10.4
        taper = 1 - max(0, (v - 0.75) / 0.25) ** 2 * 0.75
        ridge = 0.05 * abs(math.sin(u * PI)) + 0.16 * math.sin(u * PI) ** 0.6 - 0.05 * math.exp(-(((u - 0.5) / 0.05) ** 2))
        return (x * taper, y, 0.0 + ridge + 0.02 * math.sin(v * 40) * math.sin(u * 30))
    k.surface(tongue, 40, 70, [mat("gum_tongue", (1.0, 0.62, 0.62))])

    # The chair
    def seat() -> None:
        leather = mat("painted_leather", (0.24, 0.50, 0.46))
        k.cyl(0.55, 0.45, 0.2, (0, 0, 0.1), iron())
        k.cyl(0.16, 0.16, 0.6, (0, 0, 0.45), brass())
        k.box((0.95, 1.1, 0.24), (0, -0.05, 0.85), leather, bevel=0.1)
        k.box((0.9, 0.24, 1.5), (0, 0.85, 1.45), leather, (-0.5, 0, 0), 0.1)
        k.box((0.5, 0.2, 0.4), (0, 1.3, 2.25), leather, (-0.5, 0, 0), 0.09)
        k.box((0.8, 0.9, 0.18), (0, -0.95, 0.62), leather, (0.55, 0, 0), 0.08)
        for x in (-0.6, 0.6):
            k.box((0.16, 0.8, 0.1), (x, 0.1, 1.15), leather, bevel=0.045)
            k.cyl(0.03, 0.03, 0.3, (x, 0.2, 0.98), brass(), segments=12)
            for y in (-0.15, 0.2):
                k.ring(0.13, 0.025, (x, y, 1.2), mat("weave_strap", (0.48, 0.30, 0.18)), (PI / 2, 0, 0))
        k.block((1.3, 2.2, 1.2), (0, 0.05, 0.6))
        k.block((0.9, 0.3, 1.6), (0, 0.95, 1.6), (-0.5, 0, 0))
        pole = [(0.75, 0.9, 0.2), (0.95, 1.0, 2.6), (0.5, 0.4, 3.5), (0.05, -0.2, 3.1)]
        k.tube(pole, 0.045, brass(), 12)
        for p in pole[1:3]:
            k.ball(0.09, p, iron(), segments=16)
        k.lathe([(0.42, 0), (0.36, 0.16), (0.1, 0.26), (0.05, 0.3), (0.05, 0.28), (0.34, 0.12), (0.38, 0)], (0.02, -0.25, 2.8), iron(), (0.2, 0, 0))
        k.cyl(0.36, 0.36, 0.02, (0.02, -0.26, 2.84), k.glow("surgery", (0.96, 1.0, 0.92), 30, 12), (0.2, 0, 0))
    k.put(seat, (-3.4, 3.1, 0), 40)
    at = (-3.25, 2.95, 2.75)
    k.spot("both", at, (-3.1, 2.4, 0.6), (0.95, 1.0, 0.92), 700, 80, 0.14)

    def tray() -> None:
        k.cyl(0.35, 0.3, 0.06, (0, 0, 0.03), iron())
        k.cyl(0.03, 0.03, 1.1, (0, 0, 0.55), brass(), segments=12)
        k.box((1.1, 0.6, 0.05), (0, 0, 1.1), mat("metal_steel", (0.78, 0.80, 0.82), 0.25, 1.0), bevel=0.02)
        for i in range(5):
            x = -0.4 + i * 0.2
            k.cyl(0.018, 0.018, 0.42, (x, 0, 1.15), mat("metal_steel", (0.78, 0.80, 0.82), 0.25, 1.0), (PI / 2, 0, 0.1 * i), segments=8)
            k.put(lambda i=i: k.tube([(0, 0, 0), (0, -0.09, 0.0), (0.05 * (i % 3 - 1), -0.13, 0.02)], [0.018, 0.012, 0.004], iron(), 8), (x, -0.2, 1.15))
        k.block((1.1, 0.6, 1.15), (0, 0, 0.57))
    k.put(tray, (-4.9, 1.8, 0), 70)

    k.blob([((0, 0, 0), 0.24), ((0, 0, 0.35), 0.16), ((0, 0, 0.8), 0.13), ((0, 0, 1.2), 0.22)], mat("gum_tongue", (1.0, 0.62, 0.62)), 0.05)
    k.moving("uvula", [k.objs[-1]], (0, 4.9, h))
    k.dyn[-1].children[0].matrix_world.translation = (0, 4.9, h - 1.15)

    def sign() -> None:
        k.box((2.5, 0.08, 1.0), (0, 0, 0), mat("painted_cream", CREAM), bevel=0.04)
        k.text("THIS WON'T", 0.3, (0, -0.045, 0.2), mat("painted_red2", (0.70, 0.16, 0.14)))
        k.text("HURT me", 0.3, (0, -0.045, -0.2), mat("painted_red2", (0.70, 0.16, 0.14)))
    k.put(sign, (4.2, 6.9, 2.7), 0, 1, (0, 2, 0))

    def cabinet() -> None:
        k.box((1.5, 0.7, 2.2), (0, 0, 1.1), mat("painted_mint", (0.62, 0.78, 0.68)), bevel=0.05, solid=True)
        for z in (0.45, 1.05):
            k.box((1.3, 0.05, 0.5), (0, -0.36, z), mat("painted_cream", CREAM), bevel=0.03)
            k.box((0.3, 0.06, 0.05), (0, -0.41, z), brass(), bevel=0.02)
        k.box((1.3, 0.04, 0.72), (0, -0.35, 1.76), k.glow("case", (0.62, 0.95, 0.72), 1.2, 0.9), bevel=0.02)
        for i in range(4):
            k.lathe([(0, 0), (0.09, 0), (0.1, 0.03), (0.1, 0.22), (0.06, 0.26), (0.06, 0.3), (0, 0.3)], (-0.45 + i * 0.3, -0.45, 1.45), mat("plain_jar", (0.45, 0.62, 0.5), 0.1), segments=20)
    k.put(cabinet, (5.3, 2.6, 0), -78)
    k.block((0.01, 0.01, 0.01), (0, 0, -0.1))
    k.lamp("calm", (0, 0, h - 1.0), (1.0, 0.66, 0.58), 190, 0.9)
    k.lamp("calm", (4.0, -4.0, 2.6), (1.0, 0.60, 0.50), 90, 0.6)
    k.lamp("mare", (0, 0, h - 1.0), RED, 90, 0.9)
    k.lamp("mare", (4.0, -4.0, 1.2), (0.7, 0.2, 0.6), 40, 0.6)
    for x, y, r in ((3.6, -3.6, 0.5), (4.6, -2.9, 0.34), (-4.4, -3.6, 0.42)):  # sugar lumps
        k.put(lambda r=r: k.box((r * 1.6, r * 1.6, r * 1.6), (0, 0, r * 0.8), mat("plain_sugar", (0.96, 0.95, 0.92), 0.7), bevel=0.05, solid=True), (x, y, 0.02), x * 25)
    for pos, size in (((4.4, 4.4, 0.4), "large"), ((3.0, 2.6, 0.4), "medium"), ((-4.6, -4.8, 0.4), "medium"), ((4.9, -5.0, 0.4), "medium"), ((2.6, -2.2, 0.4), "small"), ((-2.6, -2.2, 0.4), "small")):
        k.spawn(pos, size)


def kerb(k: Kit) -> None:
    """Where the van waits: the last street before waking, adrift among clouds."""
    # The house front, with the way in
    boards = mat("painted_house", (0.36, 0.50, 0.56))
    cream = mat("painted_cream", CREAM)
    side = 8 - DOOR_W / 2
    for m in (-1, 1):
        x = m * (DOOR_W / 2 + side / 2)
        k.block((side, 1, 8), (x, 7.5, 4))
        for i in range(20):
            k.box((side, 0.09, 0.44), (x, 7.02 + 0.0 * i, 0.3 + i * 0.37), boards, (0.12, 0, 0), 0.015)
        k.box((0.1, 1.0, DOOR_H), (m * (DOOR_W / 2 + 0.05), 7.5, DOOR_H / 2), cream)
        k.box((0.28, 0.2, DOOR_H + 0.1), (m * (DOOR_W / 2 + 0.1), 6.92, DOOR_H / 2), cream, (0, m * 0.02, 0), 0.03)
        k.put(lambda: f.window(k, 1.7, 2.1, "home", (1.0, 0.68, 0.34), 4.5, 0.6), (m * 4.4, 6.92, 2.7))
        k.put(lambda: f.window(k, 1.4, 1.7, "home", (1.0, 0.68, 0.34), 4.5, 0.6), (m * 3.4, 6.92, 5.9))
        k.box((0.4, 0.3, 8), (m * 7.8, 6.95, 4), cream, bevel=0.03)
    for i in range(14):
        z = DOOR_H + 0.35 + i * 0.37
        k.box((DOOR_W + 0.2, 0.09, 0.44), (0, 7.02, z), boards, (0.12, 0, 0), 0.015)
    k.block((DOOR_W, 1, 5), (0, 7.5, DOOR_H + 2.5))
    k.box((DOOR_W + 1.6, 1.5, 0.16), (0, 6.4, DOOR_H + 0.45), mat("felt_roof", (0.42, 0.20, 0.22)), (0.25, 0, 0), 0.05)
    k.box((16, 0.9, 0.3), (0, 6.8, 7.9), mat("felt_roof", (0.42, 0.20, 0.22)), (0.2, 0, 0), 0.08)
    k.ball(0.16, (1.75, 6.7, 2.5), k.glow("porch", WARM, 24, 6))
    k.tube([(1.75, 6.95, 2.8), (1.75, 6.72, 2.86), (1.75, 6.7, 2.68)], 0.03, brass(), 8)
    k.lamp("both", (1.75, 6.5, 2.5), WARM, 150, 0.16)

    # A floating slab of street
    cobble = mat("tiles_cobble", (0.42, 0.44, 0.52))
    k.cyl(8.9, 8.9, 0.4, (0, 0, -0.2), cobble, segments=72)
    k.block((18, 18, 0.5), (0, 0, -0.25))
    k.box((3.0, 14.6, 0.05), (0, 0.2, 0.0), mat("boards_path", (0.75, 0.7, 0.7)), bevel=0.01)
    for a in range(0, 360, 9):
        r = math.radians(a)
        x, y = math.sin(r) * 7.7, -math.cos(r) * 7.7
        if y > 5.8:
            continue
        k.box((0.16, 0.05, 1.05), (x, y, 0.55), cream, (0, k.rand.uniform(-0.06, 0.06), r), 0.02)
        k.cyl(0.08, 0.0, 0.14, (x, y, 1.14), cream, (0, 0, r + PI / 4), segments=4)
    for z in (0.35, 0.8):
        k.tube([(math.sin(math.radians(a)) * 7.74, -math.cos(math.radians(a)) * 7.74, z) for a in range(-135, 136, 9)], 0.035, cream, 8)
    for i in range(24):
        r = (i + 0.5) / 24 * 2 * PI
        if abs(math.sin(r) * 7.95) < 2 and math.cos(r) < 0:
            continue  # the way in
        k.block((2.1, 0.4, 6), (math.sin(r) * 7.95, -math.cos(r) * 7.95, 3), (0, 0, r))
    hedge = mat("felt_hedge", (0.26, 0.38, 0.24))
    for x, y in ((-6.3, 3.6), (-6.9, 1.9), (6.4, 3.6), (6.9, 2.0), (-6.4, -3.4), (6.0, -4.0)):
        k.blob([((x + k.rand.uniform(-0.4, 0.4), y + k.rand.uniform(-0.5, 0.5), 0.35 + q * 0.16), 0.5) for q in range(5)], hedge, 0.12, solid=True)

    # Street lamp with a crescent for a lantern
    k.lathe([(0, 0), (0.26, 0), (0.22, 0.2), (0.1, 0.5), (0.07, 0.6), (0.06, 3.9), (0, 3.9)], (4.9, -4.4, 0), iron())
    k.tube([(4.9, -4.4, 3.8), (4.9, -4.4, 4.5), (4.5, -4.2, 4.8), (4.15, -4.0, 4.6)], 0.045, iron(), 10)
    k.ball(0.26, (4.15, -4.0, 4.32), k.glow("street", (1.0, 0.86, 0.56), 26, 16))
    k._solid("c", (4.9, -4.4, 2), (0, 0, 0), [0.2, 2])
    k.spot("both", (4.15, -4.0, 4.2), (3.6, -3.2, 0), (1.0, 0.84, 0.54), 700, 118, 0.2)
    k.area("both", (-9, -12, 14), (0, 0, 0), MOON, 2600, (3, 3))

    # The van, tail towards the house
    def van() -> None:
        paint = mat("painted_van", (0.80, 0.42, 0.18))
        dark = mat("painted_black", (0.13, 0.11, 0.13))
        # Letters this small get too few texels of baked light, so they carry their own.
        sign = k.glow("sign", (0.98, 0.86, 0.60), 0.20, 0.14)
        inside = mat("boards_van", (0.95, 0.82, 0.62))
        k.box((3.1, 4.4, 0.18), (0, 0, 0.62), dark, bevel=0.03, solid=True)
        k.box((2.9, 4.3, 0.05), (0, 0, 0.73), inside, bevel=0)
        for m in (-1, 1):
            k.box((0.12, 4.4, 2.5), (m * 1.5, 0, 1.95), paint, bevel=0.05, solid=True)
            k.box((0.03, 4.2, 2.3), (m * 1.42, 0, 1.92), inside, bevel=0)
            k.box((0.04, 4.0, 0.12), (m * 1.4, 0, 1.6), dark, bevel=0.01)
            turn = m * -PI / 2
            k.text("NOD & SONS", 0.56, (m * 1.58, 0, 2.6), sign, (PI / 2, 0, turn * -1), 0.012)
            k.text("REMOVALS OF THE UNWANTED", 0.215, (m * 1.58, 0, 2.18), sign, (PI / 2, 0, turn * -1), 0.01)
            k.text("est. last Tuesday", 0.16, (m * 1.58, 0, 1.9), sign, (PI / 2, 0, turn * -1), 0.01)
            k.put(lambda: k.box((1.42, 0.08, 2.4), (0.71, 0, 0), paint, bevel=0.04), (m * 1.55, 2.2, 1.95), 60 if m > 0 else 120)
            for y in (-3.3, 1.2):
                k.cyl(0.46, 0.46, 0.34, (m * 1.35, y, 0.46), mat("plain_rubber", (0.06, 0.06, 0.07), 0.8), (0, PI / 2, 0), segments=36)
                k.cyl(0.24, 0.24, 0.37, (m * 1.35, y, 0.46), cream, (0, PI / 2, 0))
                k.ball(0.09, (m * 1.55, y, 0.46), brass(), segments=16)
            k.ball(0.2, (m * 0.95, -4.52, 1.0), k.glow("head", (1.0, 0.92, 0.70), 10, 10), (1, 0.45, 1))
            k.ball(0.09, (m * 1.35, 2.26, 1.0), k.glow("tail", (1.0, 0.12, 0.08), 9, 9), segments=16)
        k.box((3.1, 4.4, 0.12), (0, 0, 3.2), paint, bevel=0.05, solid=True)
        k.box((2.9, 4.3, 0.03), (0, 0, 3.12), inside, bevel=0)
        k.box((3.0, 0.12, 2.5), (0, -2.15, 1.95), inside, bevel=0.02, solid=True)
        k.box((3.0, 1.5, 1.5), (0, -2.9, 1.35), paint, bevel=0.3, solid=True)
        k.box((2.9, 1.0, 0.85), (0, -4.0, 1.0), paint, bevel=0.25, solid=True)
        k.box((2.8, 0.9, 0.95), (0, -2.75, 2.45), paint, bevel=0.25)
        k.box((2.4, 0.06, 0.8), (0, -3.24, 2.35), k.glow("screen", (0.35, 0.50, 0.65), 0.35, 0.2), (0.12, 0, 0), 0.08)
        k.box((2.5, 0.1, 0.36), (0, -4.52, 0.72), dark, bevel=0.03)
        k.box((3.2, 0.2, 0.2), (0, -4.6, 0.42), brass(), bevel=0.07)
        # A sleeping moon on the bonnet
        k.ball(0.22, (0, -4.05, 1.55), brass(), (1, 0.6, 1))
        k.ball(0.11, (0, 0.6, 3.05), k.glow("van", (1.0, 0.86, 0.6), 24, 24), (1, 1, 0.5), segments=18)
        ramp = 0.38
        k.box((2.6, 1.9, 0.08), (0, 3.05, 0.36), inside, (-ramp, 0, 0), 0.02, True)
        for i in range(5):
            k.box((2.4, 0.06, 0.05), (0, 2.4 + i * 0.34, 0.68 - i * 0.137), dark, (-ramp, 0, 0), 0.01)
    k.put(van, (-3.0, -1.2, 0), 8, 0.95)
    k.lamp("both", (-3.1, -0.7, 2.6), (1.0, 0.82, 0.55), 95, 0.12)
    k.mark("cargo", (-3.0, -1.2, 1.7))
    k.mark("ramp", (-3.4, 2.2, 0.3))

    # Tool rack, price board, the bell that ends the job, and the parcels people come back in
    def rack() -> None:
        wood = mat("boards_crate", (1.0, 0.86, 0.62))
        k.box((3.0, 0.7, 0.1), (0, 0, 0.8), wood, bevel=0.03)
        for x in (-1.35, 1.35):
            for y in (-0.25, 0.25):
                k.box((0.1, 0.1, 0.8), (x, y, 0.4), wood, bevel=0.02)
        k.box((3.0, 0.08, 1.4), (0, 0.32, 1.5), wood, bevel=0.03)
        k.text("TOOLS", 0.32, (0, 0.27, 1.95), mat("painted_red2", (0.70, 0.16, 0.14)))
        k.text("they know what you did", 0.14, (0, 0.27, 1.68), ink())
        k.block((3.0, 0.75, 0.9), (0, 0, 0.45))
        k.block((3.0, 0.1, 2.2), (0, 0.32, 1.1))
    k.put(rack, (5.0, 0.4, 0), -80)
    for i, y in enumerate((1.35, 0.4, -0.55)):
        k.mark(f"tool{i}", (4.85 - 0.05 * i, y, 1.0))

    def easel() -> None:
        wood = mat("boards_crate", (1.0, 0.86, 0.62))
        for x in (-0.8, 0.8):
            k.box((0.08, 0.08, 2.4), (x, 0.05, 1.15), wood, (-0.1, 0, 0), 0.02)
        k.box((0.08, 0.08, 2.2), (0, 0.55, 1.05), wood, (0.25, 0, 0), 0.02)
        k.box((2.1, 0.08, 1.5), (0, 0, 1.5), wood, (-0.1, 0, 0), 0.03)
        k.block((2.0, 0.6, 2.2), (0, 0.2, 1.1))
    k.put(easel, (3.6, 5.3, 0), -24)
    k.mark("board", (3.6, 5.3, 1.5))
    k.lamp("both", (3.0, 4.2, 2.9), (1.0, 0.85, 0.6), 40, 0.2)

    k.lathe([(0, 0), (0.2, 0), (0.1, 0.12), (0.06, 0.2), (0.06, 1.0), (0, 1.0)], (-0.35, 2.1, 0), iron())
    k.lathe([(0, 0.24), (0.1, 0.22), (0.17, 0.1), (0.24, 0.0), (0.21, 0)], (-0.35, 2.1, 1.02), brass())
    k.ball(0.04, (-0.35, 2.1, 1.28), iron(), segments=14)
    k._solid("c", (-0.35, 2.1, 0.55), (0, 0, 0), [0.16, 0.55])
    k.mark("bell", (-0.35, 2.1, 1.1))
    for i, (x, y, r) in enumerate(((2.6, -5.4, 12), (1.2, -6.0, -8))):
        k.mark(f"parcel{i}", (x, y, 0))
    brown = mat("card_box", (0.95, 0.92, 0.88))
    for x, y, z, w, a in ((-6.2, -5.0 + 0.6, 0.35, 0.7, 15), (-5.5, -5.2, 0.3, 0.6, -20), (-6.0, -4.6, 0.95, 0.5, 40)):
        k.box((w, w * 0.9, w), (x, y, z), brown, (0, 0, math.radians(a)), 0.02, True)
        k.box((w * 1.01, w * 0.14, w * 1.01), (x, y, z), mat("paper_tape", (0.86, 0.74, 0.5)), (0, 0, math.radians(a)), 0.01)
    for i in range(4):
        k.mark(f"start{i}", (-0.6 + (i % 2) * 1.4, -1.6 - (i // 2) * 1.2, 0.05))


HEIGHTS = {"sleeper": 7.2, "kitchen": 5.2, "classroom": 5.0, "bathroom": 6.0, "stage": 7.0, "dentist": 4.8, "kerb": 9.0}


def main() -> None:
    args = sys.argv[sys.argv.index("--") + 1 :]
    options = dict(a[2:].split("=") for a in args if a.startswith("--"))
    for name in (a for a in args if not a.startswith("--")):
        k = Kit(name, HEIGHTS[name])
        globals()[name](k)
        k.finish(int(options.get("texels", 2048)), int(options.get("samples", 384)), 0.0 if name == "kerb" else 0.03)


if __name__ == "__main__":
    main()
