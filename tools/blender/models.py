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
from bench import Bench, Skin, above, back, front, globe, panel, quad, round_
from furniture import BRICK, MUSTARD, PLUM, TEAL, brass, ink, iron
from mathutils import Euler, Matrix, Vector
from shapes import mat

PI = math.pi
k = Bench()


def turned(points, at, angle: float, size: float):
    """Points given for a part at the origin, turned about Z, scaled and moved to at."""
    c, n = math.cos(angle), math.sin(angle)
    return [Vector(((p[0] * c - p[1] * n) * size + at[0], (p[0] * n + p[1] * c) * size + at[1], p[2] * size + at[2])) for p in points]


def glove(at, side: int, skin, size: float = 1.0, turn: float = 0.0) -> None:
    """A fat three-fingered glove hanging from at. Its palm faces -Y and its thumb -side, then it is turned."""
    def put(*points):
        return turned(points, at, turn, size)

    parts = [(put((x, 0, z))[0], r * size) for x, z, r in ((-0.02, -0.048, 0.036), (0.02, -0.048, 0.036), (0, -0.016, 0.034), (-0.024, -0.076, 0.026), (0.024, -0.076, 0.026))]
    for q in (-1, 0, 1):
        parts.append((*put((q * 0.034, 0, -0.088), (q * 0.047, -0.012, -0.126)), 0.0195 * size))
        parts.append((*put((q * 0.047, -0.012, -0.126), (q * 0.050, -0.034, -0.152 - 0.008 * (q == 0))), 0.0185 * size))
    parts.append((*put((-side * 0.036, -0.006, -0.032), (-side * 0.070, -0.022, -0.064)), 0.021 * size))
    parts.append((*put((-side * 0.070, -0.022, -0.064), (-side * 0.078, -0.036, -0.092)), 0.019 * size))
    hand = Skin(k.blob(parts, skin, 0.0085))
    # Three darts on the back, as on every good glove.
    ray = Vector((math.sin(turn), -math.cos(turn), 0))
    for q in (-1, 0, 1):
        line = [hand.at((p - ray * 2, ray), 0.0008 * size) for p in put(*((q * (0.018 + 0.004 * i), 0, -0.040 - 0.012 * i) for i in range(5)))]
        k.tube(line, 0.0024 * size, mat("plain_dart", (0.24, 0.20, 0.22), 0.8), 6)
    x, y, z = at
    k.lathe([(0.036, -0.02), (0.044, 0.0), (0.052, 0.022), (0.058, 0.034), (0.053, 0.044), (0.044, 0.036), (0.040, 0.02)], (x, y, z), skin, segments=22).scale = (size,) * 3
    k.ring(0.043 * size, 0.0055 * size, (x, y, z - 0.004 * size), mat("weave_band", (0.72, 0.62, 0.50)))


def mover() -> None:
    """A removal man, 1.15 m of felt and overalls."""
    k.begin("mover")
    cloth = mat("weave_team", (1, 1, 1))
    shirt = mat("felt_shirt", (0.90, 0.84, 0.70))
    skin = mat("felt_mover", (0.93, 0.70, 0.56))
    boot = mat("painted_boot", (0.26, 0.17, 0.12))
    white = mat("felt_glove", (0.95, 0.92, 0.84))
    thread = mat("plain_thread", (0.95, 0.80, 0.46), 0.8)
    old = mat("weave_patch", (0.74, 0.62, 0.46))

    def torso() -> None:
        belly = k.blob([((0, 0, 0.40), 0.20), ((0, -0.03, 0.50), 0.215), ((0, 0, 0.66), 0.155)], cloth, 0.02)
        chest = k.blob([((0, 0, 0.70), 0.158), ((-0.13, 0, 0.71), 0.07), ((0.13, 0, 0.71), 0.07)], shirt, 0.02)
        body = Skin(belly, chest)
        k.ring(0.150, 0.026, (0, -0.004, 0.795), shirt, (0.05, 0, 0))  # a rolled collar
        # Seams: round the waist, up the sides, down the front
        k.path(body, [round_(i / 40 * 2 * PI, 0.455) for i in range(41)], 0.0045, cloth)
        for m in (-1, 1):
            k.stitch([body.at(round_(m * 1.57, 0.30 + i * 0.03), 0.001) for i in range(12)], thread)
        k.stitch([body.at(front(0.0, 0.34 + i * 0.01), 0.001) for i in range(11)], thread)
        # Straps go over the shoulders and cross at the back
        for m in (-1, 1):
            def strap(u: float, v: float, m=m):
                a = -0.10 + v * (PI + 0.42)
                x = m * (0.098 - 0.115 * max(0.0, v - 0.45)) + (u - 0.5) * 0.046
                d = Vector((0, math.cos(a), -math.sin(a)))
                return Vector((x, 0, 0.665)) - d * 3, d
            k.surface(lambda u, v, s=strap: body.at(s(u, v), 0.010), 4, 30, [cloth]).data.materials[0].use_backface_culling = False
            for u in (0, 1):
                k.path(body, [strap(u, i / 30) for i in range(31)], 0.006, cloth, 0.007)
            for u in (0.16, 0.84):
                k.stitch([body.at(strap(u, i / 30), 0.0115) for i in range(31)], thread)
        bib = k.sew(body, panel(front, 0, 0.605, 0.262, 0.205, 0.03), cloth, thread, 0.012, 14, 0.006)
        pocket = k.sew(bib, panel(front, 0, 0.592, 0.150, 0.092, 0.02), cloth, thread, 0.009, 12, 0.005)
        k.letter(pocket, "NOD", 0.056, 0, 0.590, shirt)
        for x, z, tone in ((0.040, 0.660, MUSTARD), (0.057, 0.652, BRICK)):  # pencils
            at = bib.at(front(x, z), 0.010)
            k.cyl(0.0055, 0.0055, 0.07, (at.x, at.y, at.z - 0.02), mat(f"painted_pencil{int(tone is BRICK)}", tone), (0.12, 0, 0), segments=6)
            k.cyl(0.0055, 0.001, 0.014, (at.x, at.y - 0.004, at.z + 0.021), shirt, (0.12, 0, 0), segments=6)
        for m in (-1, 1):  # brass buttons, with their loops
            at = bib.at(front(m * 0.100, 0.688), 0.012)
            k.lathe([(0, 0.010), (0.008, 0.007), (0.017, 0.012), (0.022, 0.008), (0.023, 0), (0, 0)], at, brass(), (PI / 2 - 0.05, 0, m * 0.35), 20)
            k.sew(body, panel(lambda a, z: round_(a, z), m * 0.86, 0.455, 0.46, 0.125, 0.03), cloth, thread, 0.008, 12, 0.005)
        # Behind: two pockets, a hanky, and who he works for
        for m in (-1, 1):
            k.sew(body, panel(back, m * 0.085, 0.440, 0.105, 0.105, 0.02), cloth, thread, 0.008, 10, 0.005)
        k.sew(body, quad(back, (0.112, 0.405), (0.060, 0.430), (0.050, 0.494), (0.118, 0.496)), mat("felt_red3", (0.8, 0.2, 0.16)), None, 0.018, 8, 0.004)
        sign = k.sew(body, panel(back, 0, 0.575, 0.225, 0.098, 0.02), shirt, thread, 0.020, 12, 0.005)
        k.letter(sign, "NOD & SONS", 0.034, 0, 0.588, mat("felt_ink", (0.20, 0.14, 0.18)), ray=back)
        k.letter(sign, "removals", 0.026, 0, 0.550, mat("felt_ink", (0.20, 0.14, 0.18)), ray=back)

    body = k.joint("body", (0, 0, 0.36), build=torso)
    skull: list[Skin] = []

    def head() -> None:
        k.blob([((0, 0, 0.93), 0.175), ((0, -0.02, 0.86), 0.165), ((-0.180, 0.012, 0.915), 0.040), ((0.180, 0.012, 0.915), 0.040)], skin, 0.018)
        skull.append(Skin(k.objs[-1]))
        for m in (-1, 1):
            k.ball(0.024, (m * 0.205, -0.014, 0.915), mat("felt_ear", (0.86, 0.52, 0.42)), (0.45, 0.8, 1.15), (0, 0, m * 0.5), segments=16)
            k.ball(0.055, (m * 0.12, -0.135, 0.862), mat("felt_cheek", (0.94, 0.58, 0.48)), (1, 0.42, 0.78), (0, 0, m * 0.7), segments=20)
        k.ball(0.052, (0, -0.205, 0.905), mat("felt_nose", (0.88, 0.48, 0.40)), (1, 0.9, 0.95))
        # The lamp everyone wears, on a strap
        k.ring(0.172, 0.014, (0, 0, 1.0), mat("weave_strap", (0.32, 0.22, 0.16)), (0.1, 0, 0))
        k.lathe([(0, 0.03), (0.030, 0.028), (0.040, 0.012), (0.043, -0.018), (0.053, -0.030), (0.055, -0.038), (0.050, -0.042), (0.043, -0.034), (0, -0.030)], (0, -0.185, 1.03), brass(), (-PI / 2, 0, 0), 28)
        for i in range(12):
            a = i / 12 * 2 * PI
            k.ball(0.0035, (math.cos(a) * 0.0515, -0.2265, 1.03 + math.sin(a) * 0.0515), iron(), segments=6)
        k.ball(0.042, (0, -0.214, 1.03), mat("glow_lamp", (1.0, 0.93, 0.75), emission=1), (1, 0.32, 1), segments=20)

    top = k.joint("head", (0, 0, 0.78), body, head)
    dark = mat("plain_mouth", (0.22, 0.06, 0.08), 0.5)
    lip = mat("felt_lip", (0.62, 0.26, 0.24))

    def smile() -> None:
        line = [skull[0].at(front(x, 0.826 + 6.5 * x * x), 0.002) for x in (i * 0.012 for i in range(-5, 6))]
        k.tube(line, [0.003] + [0.0068] * 9 + [0.003], lip, 8)
        for p in (line[0], line[-1]):
            k.ball(0.008, p, lip, segments=10)

    def gasp() -> None:
        at = skull[0].at(front(0, 0.820), -0.004)
        k.ball(0.036, at, dark, (0.85, 0.34, 1.05), (-0.25, 0, 0), segments=20)
        k.ball(0.018, (at.x, at.y - 0.010, at.z - 0.018), mat("felt_tongue", (0.85, 0.36, 0.36)), (1.1, 0.5, 0.6), segments=12)
        k.box((0.030, 0.008, 0.010), (at.x, at.y - 0.012, at.z + 0.026), mat("plain_tooth", (0.95, 0.90, 0.76), 0.2), bevel=0.003)
        k.ring(0.031, 0.006, (at.x, at.y - 0.004, at.z), lip, (PI / 2 - 0.25, 0, 0)).scale = (0.98, 1.18, 1)

    k.joint("smile", (0, -0.17, 0.83), top, smile)
    k.joint("gasp", (0, -0.17, 0.82), top, gasp)
    for side, x in (("l", -1), ("r", 1)):
        def eye(x=x) -> None:  # a coat button, sewn on
            at, rot = (x * 0.068, -0.192, 0.95), (PI / 2 - 0.1, 0, x * 0.32)
            k.lathe([(0, 0.004), (0.022, 0.004), (0.026, 0.010), (0.031, 0.011), (0.036, 0.007), (0.037, 0), (0.033, -0.008), (0, -0.008)], at, mat("plain_button", (0.07, 0.06, 0.08), 0.16), rot, 32)
            face = Matrix.Translation(Vector(at)) @ Euler(rot).to_matrix().to_4x4()
            holes = [face @ Vector((a * 0.0085, b * 0.0085, 0.0062)) for a, b in ((-1, -1), (1, 1), (-1, 1), (1, -1))]
            k.threads([(holes[0], holes[1]), (holes[2], holes[3])], 0.0032, shirt)
        k.joint(f"eye_{side}", (x * 0.068, -0.19, 0.95), top, eye)

        def brow(x=x) -> None:
            line = [skull[0].at(front(x * (0.034 + 0.018 * i), 0.990 + 0.010 * math.sin(i / 4 * PI)), 0.008) for i in range(5)]
            k.tube(line, [0.006, 0.011, 0.012, 0.010, 0.004], mat("felt_brow", (0.16, 0.12, 0.12)), 8)
        k.joint(f"brow_{side}", (x * 0.070, -0.17, 0.995), top, brow)

    # One face each, so friends can tell each other apart
    hair = [mat("felt_hair0", (0.28, 0.18, 0.12)), mat("felt_hair1", (0.80, 0.42, 0.16)), mat("felt_hair2", (0.62, 0.60, 0.58)), mat("felt_hair3", (0.10, 0.09, 0.11))]
    shade = [mat("felt_hair0b", (0.38, 0.25, 0.16)), mat("felt_hair1b", (0.92, 0.55, 0.24)), mat("felt_hair2b", (0.76, 0.74, 0.72))]

    def neck_hair(tone, light) -> None:
        """Hair round the back, below any hat."""
        under = Skin(k.blob([((0, 0.055, 0.955), 0.158), ((-0.075, 0.075, 0.875), 0.075), ((0.075, 0.075, 0.875), 0.075)], tone, 0.018))
        for i in range(15):
            a = PI + (i - 7) * 0.17
            k.path(under, [globe(a + 0.03 * math.sin(j + i), 0.5 - j * 0.17, (0, 0.05, 0.94)) for j in range(6)], [0.006, 0.009, 0.010, 0.010, 0.008, 0.003], light if i % 2 else tone)

    def cap() -> None:
        neck_hair(hair[0], shade[0])
        line = [(0.182, -0.045), (0.196, -0.012), (0.224, 0.026), (0.212, 0.062), (0.150, 0.094), (0.06, 0.110), (0.0, 0.112)]

        def crown(u: float, v: float):
            a, q = u * 2 * PI, v * (len(line) - 1)
            i = min(int(q), len(line) - 2)
            r, z = (line[i][n] + (line[i + 1][n] - line[i][n]) * (q - i) for n in (0, 1))
            puff = 1 + 0.035 * abs(math.sin(a * 4)) * math.sin(v * PI)
            return (math.sin(a) * r * puff, 0.02 - math.cos(a) * r * puff * 1.04, 1.045 + z + 0.10 * (math.cos(a) * r * -0.2))
        top_ = Skin(k.spun(crown, 64, 24, cloth))
        for i in range(8):
            a = i * PI / 4
            k.path(top_, [globe(a, 0.12 + j * 0.14, (0, 0.02, 1.04)) for j in range(10)], 0.0035, cloth, 0.0005)
        k.ball(0.017, (0, 0.02, 1.158), cloth, (1, 1, 0.6), segments=14)

        def brim(u: float, v: float):
            a = (u - 0.5) * 2.3
            r = 0.180 + v * 0.105 * math.cos(a * 1.25) ** 0.5
            return (math.sin(a) * r, 0.02 - math.cos(a) * r * 1.04, 1.066 - 0.045 * v * v - 0.02 * abs(math.sin(a)))
        k.surface(brim, 28, 6, [cloth], flip=False)
        k.surface(lambda u, v: Vector(brim(u, v)) - Vector((0, 0, 0.008)), 28, 6, [cloth], flip=True)
        k.tube([Vector(brim(i / 28, 1)) - Vector((0, 0, 0.004)) for i in range(29)], 0.006, cloth, 6)
        k.stitch([Vector(brim(i / 28, 0.8)) + Vector((0, 0, 0.001)) for i in range(1, 28)], thread)
        for m in (-1, 1):  # a moustache with a comb through it
            for n, (lift, r) in enumerate(((0, 0.021), (0.010, 0.015), (-0.010, 0.013))):
                k.tube([(m * 0.004, -0.214, 0.861 + lift), (m * 0.035, -0.216, 0.850 + lift), (m * 0.075, -0.198, 0.848 + lift * 0.8), (m * 0.108, -0.170, 0.866), (m * 0.120, -0.158, 0.886)], [r, r * 1.15, r, r * 0.6, 0.003], shade[0] if n == 1 else hair[0], 10)

    def bobble() -> None:
        def knit(u: float, v: float):
            a, up = u * 2 * PI, v * 1.62
            r = 0.190 * math.cos(up - 0.06 if v < 0.98 else PI / 2) * (1 + 0.028 * abs(math.sin(a * 13)))
            return (math.sin(a) * r, 0.01 - math.cos(a) * r, 1.03 + 0.168 * math.sin(min(up, PI / 2)))
        k.spun(knit, 156, 16, cloth)

        def cuff(u: float, v: float):
            a, b = u * 2 * PI, v * 2 * PI
            r = 0.031 * (1 + 0.14 * abs(math.sin(a * 22)))
            flat = 0.180 + math.cos(b) * r * 0.75
            return (math.sin(a) * flat, 0.002 - math.cos(a) * flat, 1.012 + math.sin(b) * r * 1.15 + math.cos(a) * 0.016)
        k.spun(cuff, 176, 10, shirt)
        for i in range(70):  # a pompom, cut by hand
            z = 1 - 2 * (i + 0.5) / 70
            a, r = i * 2.39996, math.sqrt(1 - z * z)
            d = Vector((r * math.cos(a), r * math.sin(a), z))
            k.ball(0.017, Vector((0, 0.01, 1.225)) + d * (0.046 + 0.006 * math.sin(i * 7)), shirt, segments=8)
        for i, (x, z) in enumerate(((-0.13, 0.965), (-0.150, 0.955), (0.13, 0.965), (0.150, 0.955))):
            k.tube([(x, -0.125 + (i % 2) * 0.02, z + 0.02), (x * 1.13, -0.118 + (i % 2) * 0.02, z - 0.02), (x * 1.10, -0.120 + (i % 2) * 0.02, z - 0.055)], [0.014, 0.012, 0.003], hair[3], 8)
        neck_hair(hair[3], mat("felt_hair3b", (0.20, 0.18, 0.21)))
        for m in (-1, 1):
            k.ring(0.052, 0.0065, (m * 0.068, -0.206, 0.953), brass(), (PI / 2, 0, m * 0.2))
            k.tube([(m * 0.119, -0.196, 0.96), (m * 0.180, -0.10, 0.962), (m * 0.196, 0.0, 0.952), (m * 0.196, 0.035, 0.930)], 0.0045, brass(), 6)
        k.tube([(-0.018, -0.212, 0.962), (0, -0.218, 0.970), (0.018, -0.212, 0.962)], 0.0050, brass(), 6)

    def bun() -> None:
        mass = Skin(k.blob([((0, 0.03, 1.0), 0.18), ((0, 0.1, 0.92), 0.15), ((0, 0.04, 1.10), 0.10)], hair[1], 0.018))
        for i in range(30):  # combed back and up
            a = (i + 0.5) / 30 * 2 * PI
            low = 0.42 if math.cos(a) > 0.2 else -0.25
            k.path(mass, [globe(a + 0.05 * math.sin(i * 3 + j), low + (1.42 - low) * j / 7, (0, 0.04, 0.985)) for j in range(8)], [0.004, 0.009, 0.010, 0.010, 0.009, 0.008, 0.007, 0.005], shade[1] if i % 3 == 0 else hair[1])
        for i in range(3):  # and wound round
            k.tube([(math.cos(b) * (0.052 - i * 0.014), 0.045 + math.sin(b) * (0.052 - i * 0.014), 1.175 + i * 0.026 + 0.006 * math.sin(b * 2)) for b in (j / 20 * 2 * PI for j in range(21))], 0.026, hair[1] if i % 2 else shade[1], 10)
        k.ring(0.066, 0.016, (0, 0.045, 1.148), cloth)
        for m in (-1, 1):  # a bow
            k.blob([((m * 0.018, -0.030, 1.150), 0.013), ((m * 0.044, -0.034, 1.158), 0.022), ((m * 0.040, -0.034, 1.140), 0.018)], cloth, 0.011)
            for i, (x, z) in enumerate(((0.09, 0.888), (0.118, 0.902), (0.104, 0.868), (0.075, 0.872))):
                k.ball(0.0062, skull[0].at(front(m * x, z), 0.004 + 0.006 * (i < 3)), mat("felt_freckle", (0.70, 0.36, 0.22)), segments=8)
            for i in range(3):
                k.tube([(m * (0.165 + 0.008 * i), -0.045 + 0.022 * i, 0.985), (m * (0.192 + 0.006 * i), -0.050 + 0.022 * i, 0.90), (m * (0.186 + 0.006 * i), -0.052 + 0.02 * i, 0.82), (m * (0.168 + 0.01 * i), -0.066 + 0.02 * i, 0.765 + 0.012 * i)], [0.016, 0.016, 0.013, 0.003], shade[1] if i == 1 else hair[1], 8)

    def bowler() -> None:
        neck_hair(hair[2], shade[2])
        k.lathe([(0, 0.200), (0.045, 0.198), (0.090, 0.188), (0.128, 0.166), (0.152, 0.130), (0.164, 0.085), (0.168, 0.030), (0.172, 0.004), (0.200, -0.002), (0.236, 0.008), (0.254, 0.026), (0.260, 0.034), (0.256, 0.020), (0.238, -0.002), (0.200, -0.012), (0.165, -0.008)], (0, 0.01, 1.045), hair[3], segments=48)
        k.lathe([(0.1735, 0.004), (0.1735, 0.044), (0.166, 0.046), (0.166, 0.004)], (0, 0.01, 1.045), cloth, segments=48)
        k.blob([((0.176, 0.0, 1.072), 0.014), ((0.180, -0.022, 1.074), 0.014), ((0.180, 0.022, 1.074), 0.014)], cloth, 0.009)
        for i in range(7):  # a feather
            k.tube([(0.178, 0.014 + 0.002 * i, 1.075 + i * 0.016), (0.186 + 0.004 * i, 0.034 - 0.003 * i, 1.104 + i * 0.017)], [0.004, 0.0015], mat("felt_feather", (0.72, 0.20, 0.18)), 5)
        k.tube([(0.178, 0.012, 1.066), (0.180, 0.026, 1.215)], [0.004, 0.0015], shirt, 6)
        for m in (-1, 1):
            k.tube([(m * 0.003, -0.216, 0.862), (m * 0.034, -0.214, 0.852), (m * 0.070, -0.194, 0.838), (m * 0.092, -0.170, 0.812)], [0.018, 0.021, 0.015, 0.003], shade[2], 10)
            k.tube([(m * 0.176, -0.050, 0.96), (m * 0.182, -0.064, 0.90), (m * 0.166, -0.090, 0.842)], [0.012, 0.024, 0.014], hair[2], 8)
        beard = Skin(k.blob([((0, -0.150, 0.788), 0.050), ((-0.068, -0.125, 0.806), 0.046), ((0.068, -0.125, 0.806), 0.046), ((0, -0.155, 0.735), 0.036)], hair[2], 0.014))
        for i in range(9):
            x = (i - 4) * 0.020
            k.path(beard, [front(x * (1 - 0.13 * j), 0.812 - j * 0.017) for j in range(5 if abs(i - 4) < 3 else 3)], 0.0055, shade[2], 0.001)

    for i, make in enumerate((cap, bobble, bun, bowler)):
        k.joint(f"face{i}", (0, 0, 0.93), top, make)

    for side, x in (("l", -1), ("r", 1)):
        def upper_arm(x=x) -> None:
            k.ball(0.058, (x * 0.162, 0, 0.726), shirt, segments=20)
            k.tube([(x * 0.155, 0, 0.735), (x * 0.185, 0, 0.69), (x * 0.212, 0, 0.63), (x * 0.232, 0, 0.575)], [0.050, 0.059, 0.057, 0.056], shirt, 18)
            for r, z in ((0.056, 0.578), (0.058, 0.592)):  # sleeves rolled for work
                k.ring(r, 0.011, (x * (0.232 - (z - 0.578) * 0.35), 0, z), shirt, (0, x * -0.32, 0))
        upper = k.joint(f"arm_{side}", (x * 0.17, 0, 0.72), body, upper_arm)

        def fore(x=x) -> None:
            k.tube([(x * 0.230, 0, 0.585), (x * 0.238, -0.002, 0.53), (x * 0.246, -0.010, 0.455)], [0.040, 0.043, 0.036], skin, 16)
            glove((x * 0.248, -0.011, 0.448), -x, white, 1.12, -x * 1.15)
        k.joint(f"fore_{side}", (x * 0.235, 0, 0.56), upper, fore)

        def leg(x=x) -> None:
            trouser = Skin(k.tube([(x * 0.092, 0, 0.385), (x * 0.096, 0, 0.32), (x * 0.1, 0, 0.24), (x * 0.1, -0.004, 0.16), (x * 0.1, 0, 0.09)], [0.092, 0.095, 0.088, 0.085, 0.088], cloth, 24))
            for r, z in ((0.086, 0.112), (0.088, 0.094)):  # turn-ups
                k.ring(r, 0.013, (x * 0.1, 0, z), cloth)
            k.stitch([trouser.at(round_(x * 1.57, 0.14 + i * 0.02, x * 0.1), 0.001) for i in range(10)], thread)
            if x > 0:
                k.sew(trouser, panel(front, x * 0.1, 0.205, 0.098, 0.082, 0.016), old, thread, 0.006, 10, 0.004)
            shoe = Skin(k.blob([((x * 0.1, 0.004, 0.062), 0.062), ((x * 0.102, -0.052, 0.056), 0.060), ((x * 0.104, -0.104, 0.050), 0.062), ((x * 0.1, 0.040, 0.050), 0.050)], boot, 0.014))
            k.ball(0.080, (x * 0.103, -0.046, 0.016), ink(), (0.98, 1.66, 0.22), segments=28)  # welt and sole
            k.box((0.105, 0.075, 0.026), (x * 0.1, 0.048, 0.013), ink(), bevel=0.010)
            k.path(shoe, [above(x * 0.104 + dx, -0.098 - 0.02 * math.cos(dx * 30)) for dx in (i * 0.011 for i in range(-5, 6))], 0.0035, boot, 0.001)
            for i in range(3):
                y = -0.030 - i * 0.020
                k.path(shoe, [above(x * 0.103 + dx, y - 0.006 * (dx / 0.026)) for dx in (-0.026, -0.013, 0, 0.013, 0.026)], 0.0035, shirt, 0.002)
            for m in (-1, 1):
                a = shoe.at(above(x * 0.103, -0.026), 0.004)
                k.tube([a, a + Vector((m * 0.020, -0.004, 0.012)), a + Vector((m * 0.034, -0.010, 0.002)), a + Vector((m * 0.014, -0.008, 0.001))], 0.0030, shirt, 6)
        k.joint(f"leg_{side}", (x * 0.095, 0, 0.36), build=leg)
    k.end()

    k.begin("hand")  # seen in first person, reaching from the bottom of the view
    glove((0, 0, 0), 1, white, 1.3)
    k.tube([(0, 0, 0.03), (0, 0.008, 0.12), (0, 0.014, 0.20)], [0.046, 0.054, 0.058], skin, 20)
    for z, r in ((0.196, 0.070), (0.214, 0.073)):
        k.ring(r, 0.013, (0, 0.014, z), shirt)
    k.tube([(0, 0.014, 0.20), (0, 0.02, 0.4)], [0.070, 0.082], shirt, 20)
    k.end()


def lodger() -> None:
    """He lives here. He has kept everything exactly where it was. He is a lamp, more or less."""
    k.begin("lodger")
    coat = mat("felt_coat", (0.24, 0.29, 0.24))
    dark = mat("felt_coatdark", (0.17, 0.20, 0.17))
    lining = mat("velvet_lining", (0.45, 0.10, 0.14))
    glove_m = mat("felt_glove", (0.95, 0.92, 0.84))
    stripe = mat("weave_trouser", (0.27, 0.24, 0.28))
    thread = mat("plain_coatthread", (0.62, 0.58, 0.40), 0.8)
    linen = mat("weave_linen", (0.88, 0.84, 0.74))

    def torso() -> None:
        def skirt(u: float, v: float):
            a = u * 2 * PI
            r = [0.20, 0.27, 0.24, 0.30, 0.42][min(4, int(v * 4))] * (1 - (v * 4 % 1)) + [0.27, 0.24, 0.30, 0.42, 0.42][min(4, int(v * 4))] * (v * 4 % 1)
            fold = 1 + 0.10 * v * v * math.sin(a * 9 + v * 2)
            return (-math.cos(a) * r * fold * 1.05, math.sin(a) * r * fold * 0.78, 2.32 - v * 1.35)
        cloth = k.surface(skirt, 128, 40, [coat])
        k.surface(lambda u, v: Vector(skirt(u, 0.62 + v * 0.38)) * 0.985 + Vector((0, 0, 0.02)), 128, 10, [lining], flip=True)
        for v, r in ((1.0, 0.013), (0.965, 0.004)):
            k.tube([skirt(i / 128, v) for i in range(129)], r, dark, 8)
        yoke = k.blob([((-0.25, 0, 2.26), 0.11), ((0.25, 0, 2.26), 0.11), ((0, 0, 2.27), 0.17)], coat, 0.025)
        body = Skin(cloth, yoke)
        # A shirt front, a bow tie, and lapels over both
        k.sew(body, quad(front, (-0.012, 1.80), (0.040, 1.80), (0.11, 2.30), (-0.11, 2.30)), linen, None, 0.010, 14, 0)
        for z in (1.96, 2.05, 2.14):
            k.ball(0.011, body.at(front(0.004, z), 0.016), mat("plain_button", (0.07, 0.06, 0.08), 0.16), (1, 0.6, 1), segments=12)
        for m in (-1, 1):
            k.sew(body, quad(front, (0.016, 1.74), (m * 0.055 + 0.012, 1.76), (m * 0.232, 2.14), (m * 0.090, 2.15)), lining, thread, 0.022, 16, 0.008)
            k.sew(body, quad(front, (m * 0.090, 2.165), (m * 0.215, 2.185), (m * 0.150, 2.335), (m * 0.095, 2.345)), lining, thread, 0.026, 12, 0.008)
            k.blob([((m * 0.018, -0.250, 2.235), 0.020), ((m * 0.055, -0.250, 2.250), 0.034), ((m * 0.058, -0.250, 2.215), 0.030), ((m * 0.030, -0.246, 2.232), 0.024)], mat("velvet_bow", (0.10, 0.09, 0.12)), 0.012)
        k.ball(0.020, (0, -0.268, 2.234), mat("velvet_bow", (0.10, 0.09, 0.12)), (0.9, 0.8, 1.2), segments=14)

        def collar(u: float, v: float, grow: float = 0.0):  # turned up, as if it rained in here
            a = 0.62 + u * (2 * PI - 1.24)
            r = 0.120 + 0.105 * v + grow
            return (math.sin(a) * r * 1.12, -math.cos(a) * r - 0.01, 2.31 + v * (0.175 - 0.06 * math.cos(a)) - 0.02 * v * v)
        k.surface(collar, 40, 8, [coat], flip=False)
        k.surface(lambda u, v: collar(u, v, -0.008), 40, 8, [lining], flip=True)
        k.tube([collar(i / 40, 1, -0.004) for i in range(41)], 0.008, dark, 8)
        # Buttoned to the middle, then a seam to the hem
        k.path(body, [front(0.018, 1.74 - i * 0.02) for i in range(38)], 0.005, dark, 0.001)
        for i in range(5):
            at = body.at(front(0.055, 1.66 - i * 0.135), 0.008)
            k.lathe([(0, 0.006), (0.018, 0.004), (0.026, 0.011), (0.031, 0.006), (0.031, -0.006), (0, -0.006)], at, brass(), (PI / 2 + 0.12, 0, 0), 24)
            k.stitch([body.at(front(-0.012 + j * 0.004, 1.66 - i * 0.135), 0.002) for j in range(8)], thread, 0.003, 0.006, 0.003)
        for m in (-1, 1):  # deep pockets, for other people's things
            k.sew(body, panel(front, m * 0.215, 1.375, 0.165, 0.185, 0.025), coat, thread, 0.012, 14, 0.006)
            flap = k.sew(body, panel(front, m * 0.215, 1.475, 0.182, 0.070, 0.022), dark, thread, 0.024, 12, 0.007)
            k.ball(0.014, flap.at(front(m * 0.215, 1.462), 0.004), brass(), (1, 0.6, 1), segments=12)
        k.sew(body, panel(front, -0.150, 1.885, 0.085, 0.026, 0.008), dark, None, 0.014, 8, 0.004)
        k.sew(body, quad(front, (-0.180, 1.890), (-0.120, 1.890), (-0.128, 1.950), (-0.165, 1.940)), linen, None, 0.016, 8, 0.005)
        # Mended, often, by somebody with big hands
        k.sew(body, panel(lambda a, z: round_(a, z), 0.95, 1.18, 0.26, 0.13, 0.02), stripe, thread, 0.008, 10, 0.005)
        tear = [body.at(front(-0.10 + 0.012 * math.sin(i * 2.1), 1.24 - i * 0.022), 0.002) for i in range(8)]
        k.tube(tear, 0.004, mat("plain_tear", (0.05, 0.04, 0.06)), 6)
        k.threads([(p + Vector((-0.020, -0.003, 0.004)), p + Vector((0.020, -0.003, -0.004))) for p in tear[::1]], 0.003, thread)
        k.stitch([body.at(back(0, 2.28 - i * 0.03), 0.001) for i in range(40)], thread, 0.003, 0.02, 0.014)
        k.sew(body, panel(back, 0, 1.70, 0.36, 0.060, 0.02), dark, thread, 0.012, 14, 0.006)  # a half belt
        for m in (-1, 1):
            k.ball(0.020, body.at(back(m * 0.14, 1.70), 0.014), brass(), (1, 0.5, 1), segments=14)
        # Things he has rescued, hanging off him
        for x, z in ((-0.33, 1.25), (0.34, 1.35)):
            a, b = body.at(front(x * 0.62, z + 0.22), 0.02), Vector((x, -0.20, z + 0.06))
            for i in range(14):
                k.ring(0.011, 0.0032, a.lerp(b, i / 13) - Vector((0, 0, 0.03 * math.sin(i / 13 * PI))), brass(), (PI / 2 * (i % 2), 0.4, 0.4)).scale = (1, 1.4, 1)
        k.put(lambda: f.clock(k, 0.09, 3, 33), (-0.33, -0.205, 1.12))
        k.ring(0.018, 0.005, (-0.33, -0.205, 1.315), brass(), (PI / 2, 0, 0))
        for i, (length, turn) in enumerate(((0.13, -0.18), (0.10, 0.05), (0.115, 0.26))):  # keys to rooms that moved
            end = Vector((0.34 + math.sin(turn) * length, -0.200 - i * 0.012, 1.385 - math.cos(turn) * length))
            k.tube([(0.34, -0.200 - i * 0.012, 1.385), end], 0.0055, brass() if i % 2 else iron(), 8)
            k.box((0.030, 0.006, 0.022), end + Vector((0.014, 0, 0.012)), brass() if i % 2 else iron(), (0, turn, 0), 0.002)
        k.ring(0.028, 0.005, (0.34, -0.21, 1.405), iron(), (PI / 2, 0, 0))

    body = k.joint("body", (0, 0, 1.15), build=torso)

    def neck() -> None:
        k.lathe([(0.075, 0), (0.070, 0.02), (0.040, 0.05), (0.030, 0.09), (0.034, 0.11), (0.024, 0.13), (0.022, 0.24), (0.040, 0.27), (0.044, 0.30), (0.030, 0.33), (0.022, 0.36), (0.026, 0.42), (0, 0.42)], (0, -0.012, 2.30), brass(), (0.05, 0, 0), 28)
        k.tube([(0.030, 0.02, 2.36), (0.050, 0.035, 2.45), (0.034, 0.01, 2.56), (0.052, 0.02, 2.66)], 0.006, mat("weave_flex", (0.30, 0.18, 0.12)), 8)  # his flex
    stem = k.joint("neck", (0, 0, 2.3), body, neck)

    def shade() -> None:
        cloth = mat("glow_shade", (1.0, 0.74, 0.42), emission=1)

        def pleat(u: float, v: float, grow: float = 0.0):
            a = u * 2 * PI
            r = (0.17 + 0.20 * v ** 1.2 + grow) * (1 + 0.022 * math.sin(a * 36))
            return (-math.cos(a) * r, -0.04 + math.sin(a) * r, 3.13 - v * 0.42)
        k.surface(lambda u, v: pleat(u, v), 144, 6, [cloth])
        k.surface(lambda u, v: pleat(u, v, -0.012), 144, 6, [cloth], flip=True)
        for z, r, w in ((3.13, 0.172, 0.014), (3.105, 0.186, 0.006), (2.742, 0.362, 0.006), (2.712, 0.373, 0.015)):
            k.ring(r, w, (0, -0.04, z), lining)
        for i in range(8):  # the wires that hold him open
            k.tube([pleat(i / 8, j / 8, 0.006) for j in range(9)], 0.0055, lining, 6)
        for i in range(36):  # a fringe that is almost teeth
            a = i / 36 * 2 * PI
            x, y = math.cos(a) * 0.373, -0.04 + math.sin(a) * 0.373
            k.cyl(0.0045, 0.0035, 0.045, (x, y, 2.683), brass(), segments=6)
            k.ball(0.0085, (x, y, 2.658), lining, segments=8)
            k.cyl(0.0015, 0.0085, 0.040, (x, y, 2.634), brass(), segments=6)
        k.lathe([(0, 0.075), (0.012, 0.068), (0.018, 0.050), (0.010, 0.035), (0.034, 0.018), (0.050, 0.0), (0, 0)], (0, -0.04, 3.135), brass(), segments=20)
        k.lathe([(0.0, 0.006), (0.165, 0.002), (0.165, -0.004), (0.0, -0.002)], (0, -0.04, 3.13), brass(), segments=28)
        for i in range(15):  # nobody has ever dared pull it
            k.ball(0.0062, (0.135, -0.16, 2.72 - i * 0.0145), brass(), segments=8)
        k.lathe([(0, 0.03), (0.007, 0.026), (0.014, 0.004), (0.010, -0.006), (0, -0.008)], (0.135, -0.16, 2.482), brass(), segments=14)
    head = k.joint("head", (0, -0.04, 2.72), stem, shade)

    def bulb() -> None:
        k.ball(0.10, (0, -0.04, 2.90), mat("glow_bulb", (1.0, 0.9, 0.7), emission=1), (1, 1, 1.15))
    k.joint("bulb", (0, -0.04, 2.9), head, bulb)

    def jaw() -> None:
        k.ball(0.13, (0, -0.06, 2.76), mat("plain_throat", (0.20, 0.05, 0.07)), (1.35, 1, 0.55))
        gum = mat("felt_gumline", (0.55, 0.16, 0.18))
        k.tube([(math.cos(i / 32 * 2 * PI) * 0.160, -0.06 + math.sin(i / 32 * 2 * PI) * 0.119, 2.790) for i in range(33)], 0.016, gum, 8)
        for i in range(18):
            a = i / 18 * 2 * PI
            size = 1 + 0.35 * math.sin(i * 5.3)
            k.lathe([(0, 0.034), (0.013, 0.030), (0.017, 0.012), (0.010, -0.018 * size), (0, -0.036 * size)], (math.cos(a) * 0.155, -0.06 + math.sin(a) * 0.115, 2.762), mat("plain_tooth", (0.95, 0.90, 0.76), 0.2), segments=9)
    k.joint("jaw", (0, -0.04, 2.8), head, jaw)

    for side, x in (("l", -1), ("r", 1)):
        def upper_arm(x=x) -> None:
            k.tube([(x * 0.27, 0, 2.285), (x * 0.32, 0.005, 2.18), (x * 0.375, 0.015, 1.98), (x * 0.405, 0.02, 1.78), (x * 0.42, 0.02, 1.575)], [0.080, 0.088, 0.074, 0.066, 0.064], coat, 22)
            k.ring(0.086, 0.007, (x * 0.300, 0.002, 2.222), dark, (0, x * -0.55, 0))
        upper = k.joint(f"arm_{side}", (x * 0.31, 0, 2.24), body, upper_arm)

        def fore(x=x) -> None:
            sleeve = Skin(k.tube([(x * 0.42, 0.02, 1.63), (x * 0.425, 0.0, 1.45), (x * 0.43, -0.03, 1.25), (x * 0.43, -0.045, 1.08), (x * 0.43, -0.05, 0.965)], [0.060, 0.062, 0.058, 0.062, 0.073], coat, 22))
            k.sew(sleeve, panel(lambda a, z: round_(a, z, x * 0.42, 0.01), PI, 1.56, 1.5, 0.12, 0.03), stripe, thread, 0.006, 10, 0.005)
            k.lathe([(0.070, 0), (0.077, 0.004), (0.074, 0.085), (0.068, 0.090), (0.062, 0.06), (0.062, 0.0)], (x * 0.43, -0.051, 0.955), lining, segments=26)
            k.ball(0.011, (x * 0.43, -0.127, 0.995), brass(), (1, 0.6, 1), segments=10)
            k.lathe([(0.050, 0), (0.060, 0.0), (0.058, 0.05), (0.050, 0.05)], (x * 0.43, -0.052, 0.925), linen, segments=24)
            # Long gloves, longer fingers. The palm faces in and the knuckles show.
            at, turn = (x * 0.43, -0.052, 0.90), -x * 1.0
            parts = [((*turned([(0, 0, 0.05), (0, 0, -0.01)], at, turn, 1),) + (0.036,))]
            for px, pz, r in ((-0.022, -0.045, 0.036), (0.022, -0.045, 0.036), (-0.026, -0.085, 0.029), (0.026, -0.085, 0.029), (0, -0.07, 0.034)):
                parts.append((turned([(px, 0, pz)], at, turn, 1)[0], r))
            for q in range(4):
                g = q - 1.5
                reach = (0.92, 1.05, 1.0, 0.82)[q]
                a, b, c, d = turned([(g * 0.025, 0, -0.10), (g * 0.036, -0.012, -0.10 - 0.105 * reach), (g * 0.040, -0.002, -0.10 - 0.19 * reach), (g * 0.040, 0.022, -0.10 - 0.265 * reach)], at, turn, 1)
                parts += [(a, b, 0.0155), (b, 0.0175), (b, c, 0.0135), (c, 0.0150), (c, d, 0.0110)]
            a, b, c = turned([(x * 0.030, -0.006, -0.035), (x * 0.078, -0.022, -0.100), (x * 0.092, -0.034, -0.170)], at, turn, 1)
            parts += [(a, b, 0.017), (b, 0.018), (b, c, 0.0135)]
            hand = Skin(k.blob(parts, glove_m, 0.0085))
            ray = Vector((math.sin(turn), -math.cos(turn), 0))
            for q in (-1, 0, 1):
                k.tube([hand.at((p - ray * 2, ray), 0.001) for p in turned([(q * (0.016 + 0.003 * i), 0, -0.030 - 0.014 * i) for i in range(5)], at, turn, 1)], 0.0028, mat("plain_dart", (0.24, 0.20, 0.22), 0.8), 6)
        k.joint(f"fore_{side}", (x * 0.42, 0.02, 1.59), upper, fore)
        thigh = k.joint(f"leg_{side}", (x * 0.13, 0, 1.18), build=lambda x=x: k.tube([(x * 0.13, 0, 1.2), (x * 0.135, -0.01, 0.92), (x * 0.14, -0.02, 0.60)], [0.086, 0.072, 0.063], stripe, 20))

        def shin(x=x) -> None:
            k.tube([(x * 0.14, -0.02, 0.64), (x * 0.14, 0.0, 0.42), (x * 0.14, 0.018, 0.17)], [0.064, 0.060, 0.064], stripe, 20)
            k.ring(0.062, 0.012, (x * 0.14, 0.018, 0.172), stripe)
            k.tube([(x * 0.14, 0.018, 0.20), (x * 0.14, 0.02, 0.09)], 0.043, mat("felt_sock", (0.70, 0.56, 0.24)), 16)
            for i in range(3):
                k.ring(0.0435, 0.0042, (x * 0.14, 0.02, 0.155 - i * 0.016), mat("felt_sockband", (0.32, 0.16, 0.18)))
            plush = mat("velvet_slipper", PLUM)
            k.blob([((x * 0.14, 0.03, 0.058), 0.062), ((x * 0.14, -0.05, 0.052), 0.064), ((x * 0.14, -0.13, 0.050), 0.066), ((x * 0.14, -0.21, 0.054), 0.050), ((x * 0.14, -0.262, 0.082), 0.028)], plush, 0.016)
            k.ball(0.075, (x * 0.14, -0.09, 0.012), ink(), (0.95, 2.1, 0.17), segments=26)
            k.ring(0.052, 0.013, (x * 0.14, 0.022, 0.098), glove_m)
            for i in range(26):
                z = 1 - 2 * (i + 0.5) / 26
                a, r = i * 2.39996, math.sqrt(1 - z * z)
                k.ball(0.013, (x * 0.14 + r * math.cos(a) * 0.024, -0.268 + r * math.sin(a) * 0.024, 0.122 + z * 0.024), glove_m, segments=7)
        k.joint(f"shin_{side}", (x * 0.14, -0.02, 0.63), thigh, shin)
    k.end()


def eyes(at_l, at_r, size: float, tilt: float = 0.0) -> None:
    """A tool's face: two eyes and a brow over each, which come down as it takes offence."""
    for side, at in (("l", at_l), ("r", at_r)):
        x = -1 if side == "l" else 1

        def eye(at=at) -> None:
            k.ball(size, at, mat("plain_eye", (0.95, 0.93, 0.86), 0.18), segments=28)
            k.ball(size * 0.62, (at[0], at[1] - size * 0.50, at[2]), mat("plain_iris", (0.44, 0.50, 0.22), 0.25), segments=20)
            k.ball(size * 0.42, (at[0], at[1] - size * 0.76, at[2]), ink(), segments=16)
            k.ball(size * 0.09, (at[0] + size * 0.18, at[1] - size * 1.12, at[2] + size * 0.20), mat("plain_glint", (1, 1, 1), 0.1), segments=8)
        k.joint(f"eye_{side}", at, None, eye)
        k.joint(f"brow_{side}", (at[0], at[1] - size * 0.4, at[2] + size * 1.15), None,
                lambda at=at, x=x: [k.tube([(at[0] + size * q * 0.52, at[1] - size * (0.42 - 0.08 * abs(q)) - size * 0.1 * n, at[2] + size * (1.12 + 0.13 * n - 0.05 * q * q)) for q in range(-2, 3)], [size * w for w in (0.10, 0.24, 0.29, 0.24, 0.10)], mat("felt_brow", (0.16, 0.12, 0.12)), 8) for n in range(3)])


def tools() -> None:
    """Three tools with grudges. Each points along -Y, its grip near the origin."""
    stock = mat("boards_stock", (0.9, 0.7, 0.55))
    strap = mat("weave_strap", (0.32, 0.22, 0.16))
    red = mat("painted_red2", (0.70, 0.16, 0.14))

    def grip(y0: float, y1: float, top: float) -> None:
        """A handle bound in cloth tape."""
        k.tube([(0, y0, top), (0, y1, -0.16)], [0.032, 0.028], stock, 14)
        turns = 9
        k.tube([(math.cos(a) * (0.034 - 0.003 * t), y0 + (y1 - y0) * (0.12 + 0.75 * t) + math.sin(a) * (0.034 - 0.003 * t), top + (-0.16 - top) * (0.12 + 0.75 * t)) for t, a in ((i / 90, i / 90 * turns * 2 * PI) for i in range(91))], 0.0085, strap, 8)
        k.ball(0.031, (0, y1, -0.163), brass(), (1, 1, 0.45), segments=18)

    k.begin("belittler")  # a gramophone horn that talks things down
    k.box((0.10, 0.34, 0.13), (0, 0.02, 0.05), stock, bevel=0.03)
    for z in (0.112, -0.012):
        k.box((0.108, 0.348, 0.012), (0, 0.02, z), mat("boards_dark", (0.75, 0.50, 0.42)), bevel=0.005)
    for m in (-1, 1):
        k.lathe([(0, 0.004), (0.030, 0.003), (0.036, 0.007), (0.040, 0)], (m * 0.050, -0.075, 0.05), brass(), (0, m * PI / 2, 0), 24)
        for i in range(7):  # it listens, too
            a = i / 6 * 2 * PI
            r = 0.018 if i < 6 else 0
            k.ball(0.0045, (m * 0.0545, -0.075 + math.cos(a) * r, 0.05 + math.sin(a) * r), ink(), segments=8)
        for y, z in ((-0.13, 0.0), (0.17, 0.0), (-0.13, 0.10), (0.17, 0.10)):
            k.ball(0.007, (m * 0.050, y, z), brass(), (0.5, 1, 1), segments=8)
    grip(0.08, 0.13, 0.0)
    k.tube([(0, 0.12, 0.11), (0, 0.155, 0.150), (0, 0.160, 0.205), (0, 0.120, 0.245), (0, 0.06, 0.252), (0, -0.01, 0.235), (0, -0.08, 0.212)], [0.020, 0.021, 0.024, 0.027, 0.030, 0.034, 0.038], brass(), 20)
    for y, z, r in ((0.158, 0.175, 0.024), (0.03, 0.247, 0.034), (-0.06, 0.219, 0.041)):
        k.ring(r, 0.006, (0, y, z), brass(), (0.2 if y > 0.1 else PI / 2 - 0.2, 0, 0))

    def horn(u: float, v: float, sink: float = 0.0):
        a, t = u * 2 * PI, v
        r = (0.036 + 0.030 * t + 0.150 * t ** 3.2) * (1 + 0.055 * t ** 3 * (abs(math.cos(a * 4)) * 2 - 1)) - sink
        y = -0.06 - 0.29 * t - 0.018 * t ** 4 * (1 - 2 * abs(math.cos(a * 4)))
        return (math.cos(a) * r, y, 0.21 + math.sin(a) * r + 0.02 * (t - 0.3))
    k.spun(horn, 128, 26, brass())
    k.spun(lambda u, v: horn(u, 0.05 + v * 0.95, 0.005), 128, 24, red, inside=True)
    k.tube([horn(i / 128, 1, 0.002) for i in range(129)], 0.007, brass(), 8)
    for i in range(8):
        k.tube([horn(i / 8 + 1 / 16, 0.35 + j * 0.08, -0.002) for j in range(9)], 0.0035, brass(), 6)
    k.cyl(0.05, 0.05, 0.03, (0.066, 0.03, 0.05), brass(), (0, PI / 2, 0))
    k.tube([(0.08, 0.03, 0.05), (0.118, 0.03, 0.05), (0.130, 0.03, 0.062), (0.130, 0.03, 0.105)], 0.008, iron(), 10)
    k.lathe([(0, 0.05), (0.012, 0.046), (0.016, 0.025), (0.010, 0.0), (0, 0)], (0.130, 0.03, 0.098), red, segments=16)
    eyes((-0.055, 0.10, 0.165), (0.055, 0.10, 0.165), 0.042)
    k.end()

    k.begin("gulp")  # a vacuum cleaner that swallows first and asks later
    green = mat("painted_gulp", (0.30, 0.52, 0.42))
    bagcloth = mat("weave_bag", (0.62, 0.30, 0.26))
    thread = mat("plain_thread", (0.95, 0.80, 0.46), 0.8)
    bag = Skin(k.blob([((0, 0.05, 0.05), 0.15), ((0, 0.18, 0.06), 0.16), ((0, 0.3, 0.07), 0.12)], bagcloth, 0.02))
    for m in (-1, 1):
        side = [(Vector((m * 3, 0.10 + i * 0.022, 0.06 + 0.02 * math.sin(i))), Vector((-m, 0, 0))) for i in range(12)]
        k.stitch([bag.at(r, 0.001) for r in side], thread, 0.0035, 0.016, 0.010)
    k.sew(bag, quad(above, (-0.075, 0.300), (0.035, 0.330), (0.045, 0.225), (-0.065, 0.215)), mat("weave_patch", (0.74, 0.62, 0.46)), thread, 0.007, 10, 0.005)
    k.lathe([(0, 0.03), (0.022, 0.024), (0.030, 0.0), (0.024, -0.01), (0, -0.01)], (0, 0.418, 0.075), iron(), (-PI / 2, 0, 0), 18)
    k.lathe([(0.118, -0.092), (0.132, -0.085), (0.140, -0.05), (0.158, 0.02), (0.160, 0.065), (0.150, 0.080), (0.08, 0.080), (0.08, -0.092)], (0, -0.06, 0.05), green, (-PI / 2, 0, 0), 44)
    for y, r in ((0.02, 0.154), (-0.145, 0.128)):
        k.ring(r, 0.012, (0, y, 0.05), brass(), (PI / 2, 0, 0))
    for i in range(10):  # vents
        a = -0.62 + i * 0.137 if i < 5 else PI - 0.27 + (i - 5) * 0.137
        k.box((0.010, 0.085, 0.006), (math.cos(a) * 0.150, -0.055, 0.05 + math.sin(a) * 0.150), ink(), (0, -a + PI / 2, 0), 0.002)
    k.tube([(0, -0.12, 0.05), (0, -0.26, 0.04), (0, -0.36, 0.03)], [0.080, 0.062, 0.074], iron(), 24)
    for i in range(9):
        t = i / 8
        k.ring(0.078 - 0.016 * math.sin(t * PI), 0.009, (0, -0.158 - t * 0.175, 0.0475 - t * 0.016), iron(), (PI / 2, 0, 0))
    k.lathe([(0.072, 0), (0.092, 0.03), (0.125, 0.075), (0.160, 0.120), (0.168, 0.134), (0.160, 0.142), (0.148, 0.132), (0.105, 0.070), (0.060, 0.012)], (0, -0.34, 0.03), red, (PI / 2, 0, 0), 48)
    k.lathe([(0.0, 0.01), (0.062, 0.012), (0.09, 0.05), (0.088, 0.052), (0.0, 0.016)], (0, -0.34, 0.03), mat("plain_throat", (0.20, 0.05, 0.07)), (PI / 2, 0, 0), 32)
    k.blob([((0, -0.385, -0.030), 0.030), ((0, -0.430, -0.062), 0.034), ((0, -0.480, -0.092), 0.034), ((0, -0.512, -0.120), 0.026)], mat("felt_tongue", (0.85, 0.36, 0.36)), 0.014)
    for i in range(12):
        a = i / 12 * 2 * PI
        k.lathe([(0, 0.030), (0.007, 0.020), (0.015, 0.0), (0.017, -0.018), (0, -0.022)], (math.cos(a) * 0.137, -0.455, 0.03 + math.sin(a) * 0.137), mat("plain_tooth", (0.95, 0.90, 0.76), 0.2), (PI / 2, 0, 0), 10)
    for m in (-1, 1):
        k.lathe([(0, 0.012), (0.018, 0.014), (0.030, 0.010), (0.044, 0.014), (0.050, 0.004), (0.048, -0.012), (0, -0.012)], (m * 0.118, 0.16, -0.085), ink(), (0, m * PI / 2, 0), 26)
        k.ball(0.012, (m * 0.130, 0.16, -0.085), brass(), (0.6, 1, 1), segments=12)
    k.tube([(-0.12, 0.16, -0.085), (0.12, 0.16, -0.085)], 0.008, iron(), 8)
    k.tube([(0, 0.02, 0.18), (0, 0.035, 0.245), (0, 0.075, 0.280), (0, 0.13, 0.290), (0, 0.19, 0.280), (0, 0.235, 0.245), (0, 0.26, 0.19)], [0.024, 0.021, 0.021, 0.022, 0.021, 0.021, 0.024], green, 16)
    for i in range(9):
        k.ring(0.0235, 0.0052, (0, 0.085 + i * 0.012, 0.2835 + 0.006 * math.sin(i / 8 * PI)), strap, (PI / 2, 0, 0))
    k.box((0.026, 0.034, 0.014), (0, -0.115, 0.180), red, (0.3, 0, 0), 0.005)
    eyes((-0.07, -0.05, 0.195), (0.07, -0.05, 0.195), 0.045)
    k.end()

    k.begin("upsy")  # a balloon pump with ambitions
    blue, cream = mat("painted_upsy", (0.30, 0.42, 0.66)), mat("painted_cream2", (0.90, 0.84, 0.70))
    k.lathe([(0, -0.17), (0.048, -0.17), (0.055, -0.160), (0.055, 0.160), (0.048, 0.17), (0, 0.17)], (0, -0.02, 0.05), blue, (PI / 2, 0, 0), 36)
    for i in range(3):  # a fairground stripe
        k.tube([(math.cos(a) * 0.0555, -0.165 + t * 0.29, 0.05 + math.sin(a) * 0.0555) for t, a in ((j / 40, j / 40 * 2 * PI * 1.2 + i * 2 * PI / 3) for j in range(41))], 0.0075, cream, 6)
    for y in (-0.19, 0.0, 0.15):
        k.ring(0.057, 0.012, (0, y, 0.05), brass(), (PI / 2, 0, 0))
    k.cyl(0.014, 0.014, 0.2, (0, 0.24, 0.05), iron(), (PI / 2, 0, 0))
    k.tube([(math.cos(a) * 0.026, 0.165 + t * 0.145, 0.05 + math.sin(a) * 0.026) for t, a in ((i / 96, i / 96 * 8 * 2 * PI) for i in range(97))], 0.005, iron(), 6)
    k.lathe([(0, -0.105), (0.014, -0.104), (0.020, -0.092), (0.016, -0.070), (0.018, -0.02), (0.015, 0), (0.018, 0.02), (0.016, 0.070), (0.020, 0.092), (0.014, 0.104), (0, 0.105)], (0, 0.34, 0.05), stock, (0, PI / 2, 0), 18)
    grip(0.05, 0.09, 0.0)
    k.lathe([(0.034, 0), (0.034, 0.03), (0.020, 0.05), (0.018, 0.10), (0.026, 0.12), (0.026, 0.135), (0.018, 0.14), (0, 0.14)], (0, -0.19, 0.05), brass(), (PI / 2 - 0.10, 0, 0), 24)
    rubber = mat("plain_rubberred", (0.86, 0.20, 0.18), 0.25)
    k.lathe([(0, 0.165), (0.030, 0.158), (0.058, 0.132), (0.070, 0.092), (0.062, 0.052), (0.036, 0.018), (0.020, 0.004), (0.025, -0.006), (0.020, -0.012), (0.012, -0.010)], (0, -0.325, 0.068), rubber, (PI / 2 - 0.12, 0, 0), 28)
    k.cyl(0.05, 0.05, 0.02, (0.06, -0.05, 0.10), mat("paper_dial", (1.0, 0.97, 0.88)), (0, PI / 2, 0))
    k.ring(0.050, 0.007, (0.070, -0.05, 0.10), brass(), (0, PI / 2, 0))
    marks = [(Vector((0.0712, -0.05 + math.cos(a) * 0.036, 0.10 + math.sin(a) * 0.036)), Vector((0.0712, -0.05 + math.cos(a) * 0.043, 0.10 + math.sin(a) * 0.043))) for a in (-0.6 + i * 0.43 for i in range(11))]
    k.threads(marks, 0.0014, ink())
    k.threads([(Vector((0.0725, -0.05, 0.10)), Vector((0.0725, -0.078, 0.120)))], 0.0022, red)
    k.ball(0.006, (0.072, -0.05, 0.10), brass(), segments=10)
    eyes((-0.045, 0.02, 0.125), (0.045, 0.02, 0.125), 0.036)
    k.end()

    k.begin("balloon")
    k.lathe([(0, 0.62), (0.052, 0.616), (0.1, 0.602), (0.155, 0.572), (0.2, 0.53), (0.232, 0.47), (0.245, 0.4), (0.238, 0.32), (0.212, 0.24), (0.168, 0.165), (0.112, 0.095), (0.058, 0.045), (0.022, 0.018), (0.030, 0.008), (0.045, 0), (0.038, -0.004), (0.018, 0.004), (0, 0.004)], (0, 0, 0), mat("plain_balloon", (1, 1, 1), 0.18), segments=40)
    k.end()

    k.begin("tuft")  # one of the clots of dust he leaves
    k.blob([((0, 0, 0.06), 0.07), ((0.07, 0.02, 0.05), 0.05), ((-0.06, 0.03, 0.05), 0.05)], mat("felt_dust", (0.42, 0.40, 0.42)), 0.02)
    k.end()


def memories() -> None:
    wood = mat("boards_dark", (0.75, 0.50, 0.42))
    silver = mat("metal_silver", (0.86, 0.87, 0.90), 0.2, 1.0)
    puppet = mat("felt_puppet", (0.88, 0.76, 0.62))
    paper = mat("paper_dial", (1.0, 0.97, 0.88))

    k.begin("photo")
    k.box((0.52, 0.030, 0.42), (0, 0.010, 0.21), wood, bevel=0.01)
    for w, h, t, y in ((0.52, 0.42, 0.030, -0.012), (0.462, 0.362, 0.016, -0.018)):  # two mouldings
        for m in (-1, 1):
            k.box((w, 0.030, t), (0, y, 0.21 + m * (h - t) / 2), brass(), bevel=0.007)
            k.box((t, 0.030, h), (m * (w - t) / 2, y, 0.21), brass(), bevel=0.007)
    for x in (-1, 1):
        for z in (-1, 1):  # acanthus, more or less
            for q in range(3):
                a = q * PI / 4
                k.ball(0.017, (x * (0.240 - 0.026 * math.sin(a)), -0.030, 0.21 + z * (0.190 - 0.026 * math.cos(a))), brass(), (1, 0.5, 1), segments=12)
    k.box((0.44, 0.012, 0.34), (0, -0.004, 0.21), mat("paper_mount", (0.94, 0.90, 0.80)), bevel=0)
    k.box((0.375, 0.010, 0.235), (0, -0.007, 0.228), mat("paper_sepia", (0.78, 0.66, 0.48)), bevel=0)
    k.text("CLASS 3B", 0.030, (0, -0.0115, 0.082), ink(), depth=0.001)
    hairs = [mat("felt_hair0", (0.28, 0.18, 0.12)), mat("felt_hair1", (0.80, 0.42, 0.16)), mat("felt_hair3", (0.10, 0.09, 0.11))]
    for row in range(2):
        for i in range(5):
            x, z = -0.15 + i * 0.075 + (0.0 if row else 0.004), 0.155 + row * 0.082
            odd = row == 0 and i == 3
            z += 0.004 * math.sin(i * 5 + row)
            k.box((0.056, 0.014, 0.050), (x, -0.016, z), mat("felt_red3", (0.8, 0.2, 0.16)) if odd else mat("felt_uniform", (0.26, 0.28, 0.36)), bevel=0.012)
            k.threads([(Vector((x, -0.0245, z + 0.020)), Vector((x, -0.0245, z - 0.012)))], 0.003, brass())
            k.ball(0.022, (x, -0.022, z + 0.042), puppet, (1, 0.55, 1.1), segments=16)
            for m in (-1, 1):
                k.ball(0.0028, (x + m * 0.008, -0.0345, z + 0.044), ink(), segments=6)
            k.threads([(Vector((x - 0.006, -0.0342, z + (0.031 if odd else 0.034))), Vector((x + 0.006, -0.0342, z + (0.031 if odd else 0.034))))], 0.0012, ink())
            if odd:  # the haircut: a bowl was involved
                k.lathe([(0, 0.022), (0.016, 0.019), (0.027, 0.006), (0.029, -0.008), (0.022, -0.008), (0, 0.004)], (x, -0.018, z + 0.052), hairs[1], segments=18).scale = (1, 0.7, 1)
            else:
                k.ball(0.0235, (x, -0.017, z + 0.049), hairs[(i + row) % 3], (1.02, 0.5, 0.9), segments=14)
    k.box((0.10, 0.012, 0.30), (0, 0.032, 0.17), wood, (-0.05, 0, 0), 0.004)
    k.block((0.52, 0.09, 0.42), (0, 0, 0.21))
    k.end(size_class="small", mass=3, value=3)

    k.begin("trophy")
    k.box((0.2, 0.2, 0.045), (0, 0, 0.0225), wood, bevel=0.012)
    k.box((0.165, 0.165, 0.06), (0, 0, 0.072), wood, bevel=0.012)
    k.box((0.125, 0.006, 0.040), (0, -0.084, 0.070), brass(), bevel=0.004)
    k.text("2nd", 0.040, (0, -0.0885, 0.070), ink(), depth=0.001)

    def cup(u: float, v: float):
        line = [(0.078, 0.0), (0.070, 0.012), (0.034, 0.030), (0.022, 0.055), (0.021, 0.085), (0.038, 0.100), (0.040, 0.108), (0.024, 0.120), (0.046, 0.142), (0.088, 0.180), (0.115, 0.230), (0.128, 0.290), (0.134, 0.360), (0.143, 0.412), (0.148, 0.420)]
        q = v * (len(line) - 1)
        i = min(int(q), len(line) - 2)
        r, z = (line[i][n] + (line[i + 1][n] - line[i][n]) * (q - i) for n in (0, 1))
        a = u * 2 * PI
        flute = 1 + 0.030 * abs(math.sin(a * 10)) * max(0.0, 1 - abs(z - 0.19) / 0.075)
        dent = 1 - 0.16 * math.exp(-(((a - 5.5) / 0.30) ** 2) - ((z - 0.33) / 0.045) ** 2)  # somebody threw it
        return (math.cos(a) * r * flute * dent, math.sin(a) * r * flute * dent, 0.1 + z)
    k.spun(cup, 80, 42, silver)
    k.lathe([(0.147, 0.419), (0.137, 0.408), (0.126, 0.34), (0.112, 0.25), (0.075, 0.185), (0, 0.17)], (0, 0, 0.1), mat("metal_gilt", (0.86, 0.66, 0.32), 0.25, 1.0), segments=48)
    k.ring(0.147, 0.0045, (0, 0, 0.519), silver)
    k.ring(0.131, 0.004, (0, 0, 0.425), silver)
    for m in (-1, 1):
        k.tube([(m * 0.128, 0, 0.475), (m * 0.165, 0, 0.500), (m * 0.198, 0, 0.485), (m * 0.208, 0, 0.440), (m * 0.190, 0, 0.385), (m * 0.150, 0, 0.345), (m * 0.112, 0, 0.330), (m * 0.098, 0, 0.312)], [0.008, 0.011, 0.012, 0.012, 0.012, 0.011, 0.010, 0.007], silver, 14)
        k.ball(0.014, (m * 0.203, 0, 0.478), silver, segments=14)
        for i in range(7):  # laurel, for effort
            a = m * (0.25 + i * 0.19)
            k.ball(0.016, (math.sin(a) * 0.052, -0.1335 + abs(a) * 0.008, 0.425 - 0.045 * math.cos(a) - 0.01), silver, (0.36, 0.25, 1), (0, a + m * 0.7, 0), segments=10)
    k._solid("c", (0, 0, 0.26), (0, 0, 0), [0.14, 0.26])
    k.end(size_class="small", mass=4, value=4)

    k.begin("goldfish")
    glass = mat("plain_glass", (0.62, 0.80, 0.86), 0.05)
    bowl = [(0, 0), (0.105, 0), (0.125, 0.012), (0.168, 0.045), (0.198, 0.095), (0.210, 0.150), (0.206, 0.205), (0.188, 0.255), (0.160, 0.295), (0.142, 0.315), (0.139, 0.328), (0.152, 0.345), (0.158, 0.348)]
    k.joint("glass", (0, 0, 0), None, lambda: (k.lathe(bowl, (0, 0, 0), glass, segments=56), k.ring(0.156, 0.006, (0, 0, 0.346), glass)))
    k.joint("water", (0, 0, 0), None, lambda: k.lathe([(0, 0.014), (0.110, 0.014), (0.160, 0.050), (0.190, 0.098), (0.201, 0.150), (0.198, 0.205), (0.182, 0.250), (0.166, 0.272), (0, 0.272)], (0, 0, 0), mat("plain_glasswater", (0.24, 0.52, 0.60), 0.08), segments=48))
    stones = [mat(f"plain_stone{i}", c, 0.7) for i, c in enumerate(((0.86, 0.42, 0.36), (0.90, 0.82, 0.62), (0.36, 0.60, 0.62)))]
    for i in range(110):
        a, r = i * 2.39996, 0.140 * math.sqrt((i + 0.5) / 110)
        k.ball(0.0135, (math.cos(a) * r, math.sin(a) * r, 0.022 + 0.018 * (r / 0.14) ** 2 + 0.004 * math.sin(i * 3)), stones[i * 7 % 3], (1, 1, 0.7), segments=7)
    keep = mat("felt_castle", (0.76, 0.66, 0.72))  # his castle
    for x, y, h in ((-0.085, 0.030, 0.105), (-0.035, 0.055, 0.075)):
        k.cyl(0.024, 0.021, h, (x, y, 0.03 + h / 2), keep, segments=16)
        for q in range(6):
            a = q / 6 * 2 * PI
            k.box((0.009, 0.009, 0.012), (x + math.cos(a) * 0.019, y + math.sin(a) * 0.019, 0.034 + h), keep, (0, 0, a), 0.002)
    k.box((0.055, 0.016, 0.055), (-0.060, 0.044, 0.055), keep, (0, 0, 0.47), 0.004)
    k.ball(0.012, (-0.060, 0.034, 0.050), ink(), (0.8, 0.4, 1.4), segments=12)
    for i in range(5):
        x, y = 0.075 + 0.020 * math.cos(i * 2.2), 0.040 + 0.022 * math.sin(i * 2.2)
        k.tube([(x + 0.012 * math.sin(j * 1.3 + i), y + 0.008 * math.cos(j + i), 0.03 + j * (0.026 + 0.004 * (i % 3))) for j in range(7)], [0.005, 0.007, 0.007, 0.006, 0.006, 0.004, 0.001], mat("felt_weed", (0.26, 0.56, 0.30)), 6)

    def fish() -> None:  # belly up; he was only sleeping
        orange, pale = mat("plain_fish", (0.98, 0.46, 0.12), 0.3), mat("plain_fishbelly", (1.0, 0.80, 0.50), 0.3)
        scales = Skin(k.blob([((0, -0.045, 0.268), 0.030), ((0, -0.010, 0.268), 0.042), ((0, 0.030, 0.268), 0.028), ((0, 0.058, 0.268), 0.014)], orange, 0.011))
        k.ball(0.036, (0, -0.012, 0.284), pale, (0.82, 1.45, 0.75), segments=20)
        for spread, up in ((-1, 0.012), (1, 0.012), (0, 0.0)):
            k.tube([(0, 0.056, 0.268), (spread * 0.018, 0.085, 0.268 + up), (spread * 0.034, 0.118, 0.262 + up * 1.8)], [0.008, 0.013, 0.004], orange, 8)
        for m in (-1, 1):
            k.tube([(m * 0.030, -0.018, 0.276), (m * 0.055, -0.002, 0.290), (m * 0.070, 0.016, 0.284)], [0.007, 0.010, 0.003], orange, 8)
            at = scales.at((Vector((m * 3, -0.050, 0.264)), Vector((-m, 0, 0))), 0.002)
            k.ball(0.0125, at, mat("plain_eye", (0.95, 0.93, 0.86), 0.18), (0.45, 1, 1), segments=14)
            k.threads([(at + Vector((m * 0.006, a * 0.007, -0.007)), at + Vector((m * 0.006, -a * 0.007, 0.007))) for a in (-1, 1)], 0.0021, ink())
        k.ring(0.008, 0.0035, (0, -0.0755, 0.266), pale, (PI / 2, 0, 0))
        k.tube([(0, -0.030, 0.226), (0, 0.000, 0.214), (0, 0.030, 0.232)], [0.006, 0.010, 0.003], orange, 8)
    k.joint("fish", (0, 0, 0.3), None, fish)
    k._solid("c", (0, 0, 0.17), (0, 0, 0), [0.2, 0.17])
    k.end(size_class="small", mass=4, value=6, fragile=2.2)

    k.begin("globe")
    k.lathe([(0, 0), (0.168, 0), (0.172, 0.010), (0.170, 0.026), (0.156, 0.034), (0.150, 0.048), (0.146, 0.082), (0.152, 0.092), (0.146, 0.104), (0.122, 0.116), (0, 0.116)], (0, 0, 0), wood, segments=48)
    plaque = k.sew(Skin(k.cyl(0.147, 0.147, 0.05, (0, 0, 0.065), wood, segments=48)), panel(front, 0, 0.066, 0.130, 0.032, 0.008), paper, None, 0.004, 10, 0.003)
    k.letter(plaque, "that night", 0.025, 0, 0.066, ink(), 0.0015)
    k.joint("glass", (0, 0, 0), None, lambda: k.ball(0.17, (0, 0, 0.25), glass, segments=48))
    snow = mat("plain_snow", (0.92, 0.95, 1.0), 0.6)
    k.blob([((0, 0, 0.130), 0.095), ((-0.055, 0.020, 0.140), 0.062), ((0.060, 0.025, 0.138), 0.060), ((0.0, -0.060, 0.134), 0.058)], snow, 0.014)
    for m, tone in ((-1, (0.75, 0.2, 0.25)), (1, (0.2, 0.3, 0.6))):  # leaning in
        x, wool = m * 0.022 + 0.012, mat(f"felt_lover{int(m > 0)}", tone)
        k.lathe([(0, 0), (0.026, 0), (0.024, 0.02), (0.017, 0.055), (0.011, 0.070), (0, 0.072)], (x, -0.040, 0.186), wool, (0, -m * 0.16, 0), 18)
        k.ball(0.0165, (x - m * 0.011, -0.040, 0.270), puppet, segments=16)
        k.ball(0.0175, (x - m * 0.0095, -0.037, 0.274), hairs[1 if m < 0 else 2], (1, 1, 0.85), segments=14)
        k.tube([(x + m * 0.004, -0.050, 0.245), (x - m * 0.012, -0.058, 0.232), (x - m * 0.026, -0.054, 0.236)], 0.0062, wool, 8)
        k.ring(0.0125, 0.0045, (x - m * 0.008, -0.040, 0.256), mat("felt_white", (0.95, 0.92, 0.88)), (0, -m * 0.2, 0))
    k.tube([(-0.070, 0.0, 0.18), (-0.070, 0.0, 0.335), (-0.062, -0.006, 0.350), (-0.048, -0.014, 0.350)], 0.0045, iron(), 8)  # a street lamp
    k.lathe([(0, 0.014), (0.016, 0.0), (0.012, -0.002), (0, 0.002)], (-0.045, -0.016, 0.342), iron(), segments=12)
    k.ball(0.0085, (-0.045, -0.016, 0.336), mat("glow_flame", (1.0, 0.66, 0.24), emission=1), segments=10)
    for i, (r, z) in enumerate(((0.046, 0.200), (0.037, 0.232), (0.026, 0.262), (0.014, 0.290))):  # a fir
        k.lathe([(0, 0.040), (r * 0.5, 0.014), (r, -0.004), (r * 0.6, -0.002), (0, 0.004)], (0.085, 0.035, z), mat("felt_fir", (0.16, 0.36, 0.26)), segments=14)
        k.ring(r * 0.82, 0.0042, (0.085, 0.035, z + 0.002), snow)
    for i in range(46):  # still falling
        a, z = i * 2.39996, 0.20 + 0.19 * ((i * 0.618) % 1)
        r = 0.145 * math.sqrt(max(0.05, 1 - ((z - 0.25) / 0.16) ** 2)) * math.sqrt(((i * 0.381) % 1) * 0.9 + 0.1)
        k.ball(0.0036, (math.cos(a) * r, math.sin(a) * r, z), snow, segments=6)
    k._solid("c", (0, 0, 0.21), (0, 0, 0), [0.17, 0.21])
    k.end(size_class="small", mass=3, value=7, fragile=2.6)

    k.begin("phone")  # it still has one new message
    red = mat("plain_phone", (0.72, 0.10, 0.10), 0.22)
    k.box((0.4, 0.32, 0.05), (0, 0, 0.032), red, bevel=0.02)

    def shell(u: float, v: float):  # a waisted case, squarer than round
        a = u * 2 * PI
        c, n = math.cos(a), math.sin(a)
        square = (abs(c) ** 5 + abs(n) ** 5) ** (-1 / 5)
        w = 0.190 - 0.075 * v ** 0.75 + 0.018 * max(0.0, v - 0.8) * 5
        d = 0.150 - 0.055 * v ** 0.75
        return (c * square * w, n * square * d + 0.028 * v, 0.05 + 0.165 * v)
    k.spun(shell, 72, 16, red)
    k.box((0.215, 0.165, 0.02), (0, 0.030, 0.209), red, bevel=0.009)
    for m in (-1, 1):  # the cradle
        k.blob([((m * 0.095, 0.03, 0.205), 0.026), ((m * 0.105, -0.012, 0.226), 0.014), ((m * 0.105, 0.072, 0.226), 0.014)], red, 0.012)
        k.cyl(0.007, 0.007, 0.016, (m * 0.070, 0.03, 0.224), brass(), segments=12)
        for y in (-0.13, 0.13):
            k.cyl(0.018, 0.022, 0.012, (m * 0.165, y, 0.006), ink(), segments=16)
    lean = Matrix.Translation((0, -0.108, 0.142)) @ Matrix.Rotation(0.86, 4, "X")

    def dial(r: float, a: float, up: float) -> Vector:
        return lean @ Vector((math.cos(a) * r, math.sin(a) * r, up))
    k.lathe([(0, 0.010), (0.092, 0.010), (0.100, 0.004), (0.100, -0.03), (0, -0.03)], dial(0, 0, 0), paper, (0.86, 0, 0), 48)
    k.ring(0.099, 0.006, dial(0, 0, 0.008), brass(), (0.86, 0, 0))
    k.lathe([(0.036, 0.020), (0.090, 0.018), (0.092, 0.013), (0.036, 0.013)], dial(0, 0, 0), mat("metal_silver", (0.86, 0.87, 0.90), 0.2, 1.0), (0.86, 0, 0), 48)
    for i in range(10):
        a = 0.35 + i * 0.50
        k.lathe([(0, 0.0215), (0.0115, 0.0215), (0.0135, 0.0195), (0.0135, 0.012), (0, 0.012)], dial(0.066, a, 0), paper, (0.86, 0, 0), 14)
        k.ring(0.0125, 0.0022, dial(0.066, a, 0.0215), silver, (0.86, 0, 0))
        k.text(str((i + 1) % 10), 0.017, dial(0.066, a, 0.0222), ink(), (0.86, 0, 0), 0.0006)
    k.tube([dial(0.094, -0.35, 0.012), dial(0.080, -0.32, 0.026), dial(0.060, -0.28, 0.028)], 0.004, silver, 8)
    k.lathe([(0, 0.022), (0.030, 0.021), (0.034, 0.016), (0.034, 0.012), (0, 0.012)], dial(0, 0, 0), paper, (0.86, 0, 0), 28)
    k.text("PIM", 0.018, dial(0, 0, 0.0228), ink(), (0.86, 0, 0), 0.0006)
    coil = [(-0.205 + math.cos(a) * 0.014, 0.115 - t * 0.255, 0.030 + 0.010 * math.sin(t * 9) + math.sin(a) * 0.014) for t, a in ((i / 170, i / 170 * 21 * 2 * PI) for i in range(171))]
    k.tube([(-0.17, 0.13, 0.04), *coil, (-0.19, -0.150, 0.030)], 0.0048, ink(), 6)

    def handset() -> None:
        k.tube([(-0.205, 0.03, 0.238), (-0.165, 0.03, 0.262), (-0.10, 0.03, 0.276), (0, 0.03, 0.281), (0.10, 0.03, 0.276), (0.165, 0.03, 0.262), (0.205, 0.03, 0.238)], [0.034, 0.028, 0.025, 0.026, 0.025, 0.028, 0.034], red, 20)
        for m in (-1, 1):
            k.lathe([(0, 0.040), (0.030, 0.034), (0.046, 0.016), (0.056, -0.004), (0.058, -0.018), (0.052, -0.026), (0.030, -0.021), (0, -0.018)], (m * 0.206, 0.03, 0.232), red, (0, m * 0.18, 0), 30)
            k.ring(0.052, 0.0035, (m * 0.2035, 0.03, 0.217), brass(), (0, m * 0.18, 0))
    k.joint("handset", (0, 0.03, 0.25), None, handset)
    k.block((0.46, 0.32, 0.28), (0, 0, 0.14))
    k.end(size_class="small", mass=4, value=5)

    k.begin("cake")  # the birthday nobody came to
    cream, pink = mat("plain_icing", (0.97, 0.92, 0.84), 0.5), mat("plain_pinkicing", (0.93, 0.56, 0.62), 0.45)
    sponge = mat("felt_sponge", (0.86, 0.66, 0.38))
    k.lathe([(0, 0.0), (0.40, 0.0), (0.44, 0.010), (0.462, 0.026), (0.455, 0.034), (0.42, 0.026), (0, 0.026)], (0, 0, 0), silver, segments=64)
    for i in range(48):  # a doily
        a = i / 48 * 2 * PI
        k.ball(0.017, (math.cos(a) * 0.428, math.sin(a) * 0.428, 0.031), paper, (1, 1, 0.22), segments=10)
    for tier, (z, r) in enumerate(((0.13, 0.4), (0.33, 0.29), (0.5, 0.19))):
        k.lathe([(0, -0.095), (r, -0.095), (r, 0.066), (r - 0.012, 0.086), (r - 0.032, 0.095), (0, 0.095)], (0, 0, z), cream, segments=64)
        k.ring(r + 0.0005, 0.0045, (0, 0, z - 0.02), sponge)
        n = int(r * 62)
        for i in range(n):  # piped shells below, icing that ran above
            a = i / n * 2 * PI
            k.lathe([(0, 0.030), (0.010, 0.022), (0.022, 0.004), (0.026, -0.012), (0.018, -0.020), (0, -0.020)], (math.cos(a) * (r + 0.006), math.sin(a) * (r + 0.006), z - 0.076), pink, segments=8)
            drop = 0.028 + (0.045 if tier else 0.022) * (((i * 7 + tier * 3) % 5) / 4)
            b = a + 0.5 / n * 2 * PI
            c, q = math.cos(b), math.sin(b)
            k.tube([(c * (r - 0.055), q * (r - 0.055), z + 0.096), (c * (r - 0.016), q * (r - 0.016), z + 0.094), (c * (r + 0.004), q * (r + 0.004), z + 0.070), (c * (r + 0.005), q * (r + 0.005), z + 0.070 - drop), (c * (r + 0.003), q * (r + 0.003), z + 0.058 - drop)], [0.016, 0.022, 0.019, 0.014, 0.004], pink, 8)
        k.lathe([(0, 0.0965), (r - 0.05, 0.0965), (r - 0.022, 0.092), (r - 0.05, 0.088)], (0, 0, z), pink, segments=48)
        for i in range(8 - tier * 2):
            a = (i + 0.5) / (8 - tier * 2) * 2 * PI
            if tier < 2:
                k.ball(0.021, (math.cos(a) * (r - 0.052), math.sin(a) * (r - 0.052), z + 0.115), mat("plain_cherry", (0.70, 0.05, 0.10), 0.12), segments=14)
                k.tube([(math.cos(a) * (r - 0.052), math.sin(a) * (r - 0.052), z + 0.132), (math.cos(a) * (r - 0.060), math.sin(a) * (r - 0.045), z + 0.168)], 0.0022, mat("felt_weed", (0.26, 0.56, 0.30)), 5)
    k.letter(Skin(k.cyl(0.4005, 0.4005, 0.1, (0, 0, 0.12), cream, segments=64)), "many happy returns", 0.050, 0, 0.104, mat("plain_writing", (0.62, 0.14, 0.24), 0.4), 0.003)
    for i in range(5):
        a = i / 5 * 2 * PI
        x, y = math.cos(a) * 0.105, math.sin(a) * 0.105
        wax = mat(f"painted_candle{i % 3}", (TEAL, MUSTARD, BRICK)[i % 3])
        k.cyl(0.012, 0.012, 0.13, (x, y, 0.65), cream, segments=12)
        k.tube([(x + math.cos(b) * 0.0118, y + math.sin(b) * 0.0118, 0.588 + t * 0.125) for t, b in ((j / 40, j / 40 * 4 * 2 * PI) for j in range(41))], 0.0045, wax, 6)
        k.lathe([(0, 0.010), (0.016, 0.004), (0.020, -0.006), (0, -0.006)], (x, y, 0.600), pink, segments=12)
        k.tube([(x, y, 0.712), (x + 0.002, y, 0.728)], 0.0018, ink(), 5)
        k.lathe([(0, 0.048), (0.006, 0.030), (0.0135, 0.010), (0.010, -0.004), (0, -0.008)], (x + 0.002, y, 0.730), mat("glow_flame", (1.0, 0.66, 0.24), emission=1), segments=12)
    k._solid("c", (0, 0, 0.15), (0, 0, 0), [0.44, 0.15])
    k._solid("c", (0, 0, 0.45), (0, 0, 0), [0.27, 0.16])
    k.end(size_class="medium", mass=10, value=8, fragile=3.2)

    k.begin("jack")
    yellow, crimson = mat("painted_yellow", MUSTARD), mat("painted_red2", (0.70, 0.16, 0.14))
    k.box((0.47, 0.47, 0.47), (0, 0, 0.25), mat("painted_jack", (0.24, 0.42, 0.62)), bevel=0.01)
    for q in range(4):
        a = q * PI / 2
        c, n = math.cos(a), math.sin(a)
        k.box((0.05, 0.05, 0.5), (0.226 * (c - n), 0.226 * (n + c), 0.25), yellow, bevel=0.012)
        for z in (0.024, 0.476):
            k.box((0.42, 0.045, 0.046), (n * 0.228, -c * 0.228, z), yellow, (0, 0, a), 0.012)
        for x in (-1, 1):  # brass corners
            for z in (0.028, 0.472):
                k.ball(0.011, (n * 0.254 + c * x * 0.222, -c * 0.254 + n * x * 0.222, z), brass(), segments=12)
        k.lathe([(0.150, 0), (0.150, 0.006), (0.138, 0.010), (0.130, 0.006), (0.130, 0)], (n * 0.234, -c * 0.234, 0.25), crimson, (PI / 2, 0, a), 40)
        k.text("?!%&"[q], 0.27, (n * 0.238, -c * 0.238, 0.25), yellow, (PI / 2, 0, a), 0.008)
    k.lathe([(0.030, 0), (0.026, 0.012), (0.012, 0.014), (0, 0.014)], (0.252, 0, 0.25), brass(), (0, PI / 2, 0), 18)
    k.tube([(0.25, 0, 0.25), (0.325, 0, 0.25), (0.338, 0, 0.262), (0.340, 0, 0.35)], 0.011, brass(), 10)
    k.lathe([(0, 0.058), (0.018, 0.052), (0.024, 0.032), (0.014, 0.006), (0.018, 0), (0, 0)], (0.34, 0, 0.345), crimson, segments=18)

    def lid() -> None:
        k.box((0.5, 0.5, 0.03), (0, 0, 0.515), yellow, bevel=0.010)
        k.box((0.40, 0.40, 0.012), (0, 0, 0.533), mat("painted_jack", (0.24, 0.42, 0.62)), bevel=0.005)
        k.lathe([(0, 0.004), (0.12, 0.004), (0.12, 0), (0, 0)], (0, 0, 0.539), crimson, segments=5)
        for m in (-1, 1):
            k.cyl(0.012, 0.012, 0.07, (m * 0.15, 0.252, 0.503), brass(), (0, PI / 2, 0), segments=12)
        k.box((0.05, 0.012, 0.045), (0, -0.256, 0.498), brass(), bevel=0.004)
    k.joint("lid", (0, 0.25, 0.5), None, lid)

    def clown() -> None:
        ruddy, orange = mat("plain_rednose", (0.85, 0.10, 0.10), 0.2), mat("felt_orange", (0.93, 0.45, 0.12))
        k.tube([(math.cos(a) * 0.1, math.sin(a) * 0.1, 0.06 + t * 0.32) for t, a in ((i / 144, i / 144 * 7 * 2 * PI) for i in range(145))], 0.012, iron(), 8)

        def ruff(u: float, v: float):
            a = u * 2 * PI
            r = 0.055 + 0.125 * v
            return (math.cos(a) * r, math.sin(a) * r, 0.385 - 0.020 * v + 0.026 * v * math.sin(a * 13))
        k.surface(ruff, 156, 6, [mat("velvet_ruff", (0.92, 0.86, 0.78))])
        k.tube([ruff(i / 156, 1) for i in range(157)], 0.004, crimson, 6)
        face = Skin(k.blob([((0, 0, 0.5), 0.13), ((0, -0.02, 0.44), 0.11)], mat("felt_white", (0.95, 0.92, 0.88)), 0.016))
        k.ball(0.042, (0, -0.148, 0.490), ruddy, segments=24)
        for m in (-1, 1):
            k.ball(0.034, face.at(front(m * 0.056, 0.545), -0.012), mat("plain_eye", (0.95, 0.93, 0.86), 0.18), segments=20)
            k.ball(0.016, face.at(front(m * 0.050, 0.543), 0.012), ink(), segments=14)
            k.sew(face, quad(front, (m * 0.050, 0.578), (m * 0.064, 0.578), (m * 0.059, 0.612), (m * 0.055, 0.612)), mat("felt_clownblue", (0.22, 0.36, 0.68)), None, 0.003, 6, 0.002)
            k.path(face, [front(m * (0.030 + 0.012 * i), 0.600 + 0.008 * i - 0.0022 * i * i) for i in range(5)], [0.003, 0.006, 0.006, 0.005, 0.002], ink(), 0.004)
            k.ball(0.024, face.at(front(m * 0.082, 0.470), 0.0), mat("felt_cheek", (0.94, 0.58, 0.48)), (1, 0.35, 1), segments=14)
            for i in range(16):  # curls
                z = 1 - 2 * (i + 0.5) / 16
                a, r = i * 2.39996, math.sqrt(1 - z * z)
                k.ball(0.028, (m * 0.140 + r * math.cos(a) * 0.044, 0.010 + r * math.sin(a) * 0.050, 0.550 + z * 0.052), orange, segments=9)
        grin = [front(x, 0.415 + 4.2 * x * x) for x in (i * 0.0125 for i in range(-7, 8))]
        k.path(face, grin, [0.004] + [0.015] * 13 + [0.004], ruddy, 0.002)
        k.path(face, grin[2:-2], 0.0065, ink(), 0.013)
        teeth = [face.at(front(x, 0.420 + 4.2 * x * x), 0.017) for x in (i * 0.0125 for i in range(-4, 5))]
        k.threads([(p, p - Vector((0, 0, 0.011))) for p in teeth], 0.0048, mat("plain_tooth", (0.95, 0.90, 0.76), 0.2))
        k.lathe([(0.092, 0), (0.088, 0.012), (0.045, 0.110), (0.010, 0.195), (0, 0.200)], (0, 0, 0.605), yellow, (-0.06, 0.10, 0), 32)
        for i, z in enumerate((0.040, 0.095, 0.145)):
            k.ball(0.017 - i * 0.003, (0.013 + i * 0.006, -0.076 + i * 0.024, 0.612 + z), crimson, segments=12)
        k.ball(0.028, (0.022, 0.012, 0.805), crimson, segments=16)
    k.joint("clown", (0, 0, 0.1), None, clown)
    k.block((0.5, 0.5, 0.53), (0, 0, 0.265))
    k.end(size_class="medium", mass=9, value=7)

    k.begin("postbox")  # everything he never sent
    post = mat("painted_post", (0.76, 0.14, 0.12))
    k.lathe([(0, 0), (0.285, 0), (0.285, 0.06), (0.268, 0.078), (0.262, 0.10), (0.25, 0.11), (0.25, 0.09), (0, 0.09)], (0, 0, 0), ink(), segments=48)
    drum = Skin(k.cyl(0.25, 0.25, 0.80, (0, 0, 0.475), post, segments=64))
    for z in (0.135, 0.845):
        k.ring(0.251, 0.011, (0, 0, z), post)
    k.lathe([(0, 0.145), (0.05, 0.143), (0.11, 0.132), (0.18, 0.105), (0.245, 0.062), (0.286, 0.018), (0.300, 0.004), (0.303, -0.012), (0.292, -0.030), (0.262, -0.036), (0.250, -0.050), (0.2, -0.050)], (0, 0, 0.9), post, segments=64)
    k.lathe([(0.030, 0), (0.026, 0.016), (0.014, 0.022), (0.020, 0.036), (0.012, 0.050), (0, 0.054)], (0, 0, 1.040), post, segments=20)
    hood = [round_(a, 0.785 - 0.02 * (a / 0.62) ** 2) for a in (-0.62 + i * 0.124 for i in range(11))]
    k.path(drum, hood, 0.020, post, 0.012, 10)
    k.sew(drum, panel(lambda a, z: round_(a, z), 0, 0.738, 1.02, 0.050, 0.012), ink(), None, 0.003, 12, 0.004)
    door = [panel(lambda a, z: round_(a, z), 0, 0.420, 1.24, 0.500, 0.035)(u, v) for u, v in [(i / 12, 0) for i in range(12)] + [(1, i / 20) for i in range(20)] + [(1 - i / 12, 1) for i in range(12)] + [(0, 1 - i / 20) for i in range(21)]]
    k.path(drum, door, 0.006, post, 0.002)
    for z in (0.28, 0.56):
        k.path(drum, [round_(-0.70, z + dz) for dz in (-0.03, 0, 0.03)], 0.011, iron(), 0.006, 10)
    at = drum.at(round_(0.50, 0.42), 0.004)
    k.lathe([(0.020, 0), (0.018, 0.006), (0, 0.007)], at, brass(), (PI / 2, 0, 0.50), 18)
    k.box((0.004, 0.006, 0.014), at + Vector((0.003, -0.007, 0)), ink(), (0, 0, 0.5), 0.001)
    notice = k.sew(drum, panel(front, 0, 0.500, 0.235, 0.155, 0.006), paper, None, 0.006, 12, 0.004)
    k.letter(notice, "SORRY", 0.062, 0, 0.525, ink())
    k.letter(notice, "next collection: never", 0.021, 0, 0.468, crimson)
    for x in (-0.105, 0.105):
        for z in (0.435, 0.565):
            k.ball(0.005, notice.at(front(x, z), 0.001), brass(), segments=8)
    stamp = mat("painted_stamp", (0.58, 0.22, 0.34))
    for i in range(8):
        turn = ((0.30 * (i % 3) - 0.30), 0.09 * i - 0.30, 0.17 * i - 0.55)
        spot = Vector((0.018 * (i - 3.5), -0.272 - 0.022 * (i % 3), 0.705 + 0.0105 * i))
        k.box((0.2, 0.13, 0.006), spot, mat("paper_letter", (0.97, 0.94, 0.86)), turn, 0.002)
        frame = Matrix.Translation(spot) @ Euler(turn).to_matrix().to_4x4()
        k.box((0.026, 0.030, 0.0072), frame @ Vector((0.078, 0.042, 0)), stamp, turn, 0.001)
        k.threads([(frame @ Vector((-0.045, y, 0.0036)), frame @ Vector((0.030 - 0.02 * n, y, 0.0036))) for n, y in enumerate((0.012, -0.006, -0.024))], 0.0014, ink())
    k._solid("c", (0, 0, 0.5), (0, 0, 0), [0.28, 0.5])
    k.end(size_class="medium", mass=14, value=9)

    k.begin("clock")  # father's, and still ticking
    k.box((0.62, 0.42, 0.10), (0, 0, 0.07), wood, bevel=0.02)
    k.box((0.56, 0.38, 0.28), (0, 0, 0.25), wood, bevel=0.012)
    k.box((0.62, 0.42, 0.045), (0, 0, 0.405), wood, bevel=0.02)
    k.box((0.40, 0.02, 0.17), (0, -0.192, 0.25), wood, bevel=0.012)
    for m in (-1, 1):
        for y in (-0.16, 0.16):
            k.lathe([(0, 0), (0.030, 0), (0.045, 0.014), (0.036, 0.034), (0, 0.034)], (m * 0.26, y, 0), wood, segments=18)
    k.box((0.44, 0.32, 1.1), (0, 0, 0.95), wood, bevel=0.012)
    k.box((0.26, 0.02, 0.76), (0, -0.158, 0.95), mat("plain_darkglass", (0.12, 0.14, 0.17), 0.08), bevel=0.005)
    for m in (-1, 1):  # the case door, its columns, and the hood's
        k.box((0.035, 0.026, 0.84), (m * 0.147, -0.166, 0.95), wood, bevel=0.009)
        k.box((0.33, 0.026, 0.035), (0, -0.166, 0.95 + m * 0.402), wood, bevel=0.009)
        for x, y, z, h, r in ((0.205, -0.158, 0.45, 1.00, 0.017), (0.280, -0.212, 1.47, 0.55, 0.019)):
            k.lathe([(0, 0), (r * 1.6, 0), (r * 1.6, 0.02), (r, 0.04), (r * 1.08, h * 0.5), (r * 0.9, h - 0.04), (r * 1.6, h - 0.02), (r * 1.6, h), (0, h)], (m * x, y, z), wood, segments=16)
            for q in (0.030, h - 0.030):
                k.ring(r * 1.08, 0.005, (m * x, y, z + q), brass())
    k.ball(0.014, (0.147, -0.186, 0.98), brass(), segments=14)
    k.box((0.62, 0.42, 0.055), (0, 0, 1.455), wood, bevel=0.02)
    k.box((0.56, 0.38, 0.6), (0, 0, 1.75), wood, bevel=0.012)
    k.ring(0.242, 0.016, (0, -0.196, 1.75), brass(), (PI / 2, 0, 0))
    k.put(lambda: f.clock(k, 0.23, 7, 5), (0, -0.2, 1.52))
    for x in (-1, 1):
        for z in (-1, 1):
            k.lathe([(0, 0.010), (0.012, 0.008), (0.030, 0.004), (0.036, 0)], (x * 0.215, -0.192, 1.75 + z * 0.215), brass(), (PI / 2, 0, 0), 8)
    k.box((0.7, 0.48, 0.045), (0, 0, 2.045), wood, bevel=0.018)
    k.box((0.64, 0.44, 0.03), (0, 0, 2.082), wood, bevel=0.010)
    for m in (-1, 1):  # a swan neck, with a rose at each end
        k.tube([(m * 0.325, -0.19, 2.105), (m * 0.280, -0.19, 2.125), (m * 0.220, -0.19, 2.185), (m * 0.150, -0.19, 2.225), (m * 0.090, -0.19, 2.215), (m * 0.065, -0.19, 2.180), (m * 0.085, -0.19, 2.152)], [0.020, 0.026, 0.028, 0.028, 0.026, 0.022, 0.014], wood, 14)
        k.box((0.23, 0.05, 0.05), (m * 0.21, -0.18, 2.115), wood, bevel=0.01)
        k.lathe([(0, 0.014), (0.010, 0.010), (0.024, 0.012), (0.028, 0)], (m * 0.085, -0.212, 2.170), brass(), (PI / 2, 0, 0), 10)
        k.lathe([(0, 0.075), (0.008, 0.062), (0.024, 0.040), (0.026, 0.024), (0.012, 0.010), (0.022, 0), (0, 0)], (m * 0.30, -0.18, 2.10), brass(), segments=18)
    k.lathe([(0, 0.125), (0.007, 0.105), (0.018, 0.085), (0.042, 0.055), (0.044, 0.035), (0.020, 0.012), (0.034, 0), (0, 0)], (0, -0.18, 2.10), brass(), segments=22)

    def pendulum() -> None:
        k.cyl(0.006, 0.006, 0.5, (0, -0.176, 1.1), brass(), segments=8)
        k.lathe([(0, 0.012), (0.040, 0.010), (0.062, 0.004), (0.070, 0.0), (0, 0.0)], (0, -0.176, 0.84), brass(), (PI / 2, 0, 0), 36)
        k.ring(0.052, 0.003, (0, -0.186, 0.84), brass(), (PI / 2, 0, 0))
        k.lathe([(0, 0), (0.012, 0.004), (0.010, 0.020), (0, 0.022)], (0, -0.176, 0.755), brass(), segments=12)
    k.joint("pendulum", (0, -0.19, 1.35), None, pendulum)
    k.block((0.62, 0.42, 0.42), (0, 0, 0.21))
    k.block((0.44, 0.34, 1.1), (0, 0, 0.95))
    k.block((0.66, 0.46, 0.6), (0, 0, 1.78))
    k.end(size_class="large", mass=34, value=13)

    k.begin("piano")  # seven years of lessons
    dark = mat("painted_piano", (0.24, 0.13, 0.12))
    k.box((1.5, 0.42, 1.1), (0, 0.12, 0.6), dark, bevel=0.015)
    k.box((1.56, 0.5, 0.032), (0, 0.12, 1.180), dark, bevel=0.012)
    k.box((1.53, 0.47, 0.026), (0, 0.12, 1.152), dark, bevel=0.010)
    k.box((1.5, 0.36, 0.075), (0, -0.24, 0.615), dark, bevel=0.02)
    k.box((1.40, 0.030, 0.125), (0, -0.112, 0.765), dark, (-0.10, 0, 0), 0.008)
    k.box((1.40, 0.014, 0.012), (0, -0.140, 0.700), mat("felt_red3", (0.8, 0.2, 0.16)), bevel=0.004)  # the felt behind the keys
    k.text("Pim & Daughters", 0.045, (0, -0.131, 0.775), brass(), (PI / 2 - 0.10, 0, 0), 0.002)
    for m in (-1, 1):
        k.box((0.075, 0.38, 0.095), (m * 0.712, -0.235, 0.700), dark, bevel=0.022)
        k.cyl(0.048, 0.048, 0.075, (m * 0.712, -0.392, 0.700), dark, (0, PI / 2, 0), segments=24)
        k.lathe([(0, 0), (0.050, 0), (0.054, 0.02), (0.034, 0.04), (0.030, 0.07), (0.046, 0.10), (0.036, 0.13), (0.030, 0.17), (0.052, 0.27), (0.058, 0.35), (0.040, 0.43), (0.036, 0.45), (0.054, 0.48), (0.054, 0.52), (0, 0.52)], (m * 0.68, -0.36, 0.06), dark, segments=22)
        k.box((0.13, 0.42, 0.06), (m * 0.68, -0.20, 0.035), dark, bevel=0.018)
        for x, w, z, h in ((0.355, 0.58, 0.33, 0.36), (0.51, 0.36, 0.98, 0.24)):  # panels, framed
            for q in (-1, 1):
                k.box((w, 0.024, 0.022), (m * x, -0.096, z + q * h / 2), dark, bevel=0.008)
                k.box((0.022, 0.024, h), (m * x + q * w / 2, -0.096, z), dark, bevel=0.008)
        # Sconces, lit for nobody
        k.lathe([(0.034, 0), (0.030, 0.006), (0.012, 0.012), (0, 0.014)], (m * 0.51, -0.094, 0.98), brass(), (PI / 2, 0, 0), 22)
        k.tube([(m * 0.51, -0.10, 0.98), (m * 0.51, -0.16, 0.955), (m * 0.51, -0.205, 0.965), (m * 0.51, -0.215, 1.0), (m * 0.51, -0.215, 1.02)], 0.008, brass(), 10)
        k.lathe([(0, 0), (0.012, 0.002), (0.036, 0.012), (0.040, 0.018), (0.016, 0.014), (0.015, 0.030), (0, 0.030)], (m * 0.51, -0.215, 1.015), brass(), segments=20)
        k.lathe([(0.0125, 0), (0.0125, 0.078), (0.016, 0.082), (0.010, 0.092), (0, 0.090)], (m * 0.51, -0.215, 1.035), mat("plain_wax", (0.95, 0.9, 0.78), 0.4), segments=14)
        k.tube([(m * 0.51 + 0.012, -0.219, 1.122), (m * 0.51 + 0.015, -0.221, 1.090), (m * 0.51 + 0.014, -0.221, 1.070)], [0.003, 0.004, 0.005], mat("plain_wax", (0.95, 0.9, 0.78), 0.4), 6)
        k.lathe([(0, 0.044), (0.005, 0.028), (0.0115, 0.010), (0.009, -0.002), (0, -0.006)], (m * 0.51, -0.215, 1.134), mat("glow_flame", (1.0, 0.66, 0.24), emission=1), segments=12)
    ivory = mat("plain_tooth", (0.95, 0.90, 0.76), 0.2)
    for i in range(24):
        gone = i == 15  # knocked out, one Thursday
        if not gone:
            k.box((0.0515, 0.22, 0.03), (-0.62 + i * 0.054, -0.28, 0.685 - (0.012 if i == 6 else 0)), ivory, (0.03 if i == 6 else 0, 0, 0), 0.004)
        if i % 7 not in (2, 6) and i < 23:
            k.box((0.028, 0.13, 0.034), (-0.593 + i * 0.054, -0.24, 0.712), mat("plain_ebony", (0.05, 0.04, 0.05), 0.2), bevel=0.006)
    k.box((0.72, 0.045, 0.018), (0, -0.135, 0.850), dark, bevel=0.006)
    for m, words in ((-1, ("scales.", "again.")), (1, ("AGAIN.", "again."))):
        k.box((0.215, 0.006, 0.285), (m * 0.109, -0.135, 0.995), mat("paper_exam", (0.97, 0.95, 0.88)), (-0.12, 0, m * 0.06), 0.002)
        page = Matrix.Translation((m * 0.109, -0.139, 0.995)) @ Euler((-0.12, 0, m * 0.06)).to_matrix().to_4x4()
        staves = [(page @ Vector((-0.088, 0, z + n * 0.0065)), page @ Vector((0.088, 0, z + n * 0.0065))) for z in (0.045, 0.0, -0.045, -0.09) for n in range(5)]
        k.threads(staves, 0.0008, ink())
        for n in range(18):
            k.ball(0.0052, page @ Vector((-0.075 + (n % 6) * 0.029, -0.001, 0.045 - (n // 6) * 0.045 + ((n * 5) % 5) * 0.0055)), ink(), (1.2, 0.4, 0.9), segments=8)
        k.text(words[m > 0], 0.032, page @ Vector((0, -0.002, 0.112)), mat("painted_red2", (0.70, 0.16, 0.14)) if m > 0 else ink(), (PI / 2 - 0.12, 0, m * 0.06), 0.0008)
    for x in (-0.09, 0, 0.09):  # pedals
        k.tube([(x, -0.09, 0.075), (x, -0.16, 0.070), (x, -0.205, 0.060), (x, -0.235, 0.058)], [0.010, 0.011, 0.018, 0.014], brass(), 12)
    k.box((0.34, 0.03, 0.09), (0, -0.098, 0.085), dark, bevel=0.010)
    for m in (-1, 1):
        k.cyl(0.05, 0.05, 0.04, (m * 0.65, 0.12, 0.03), brass(), (0, PI / 2, 0), segments=20)
    k.block((1.5, 0.46, 1.2), (0, 0.12, 0.6))
    k.block((1.5, 0.38, 0.14), (0, -0.24, 0.64))
    k.block((1.4, 0.06, 0.55), (0, -0.36, 0.3))
    k.end(size_class="large", mass=52, value=16)

    k.begin("horse")  # it was never this big
    fur = mat("painted_horse", (0.86, 0.80, 0.70))
    hide = Skin(k.blob([((0, -0.3, 0.75), 0.22), ((0, 0.3, 0.76), 0.23), ((0, 0, 0.74), 0.21), ((0, -0.45, 0.95), 0.15), ((0, -0.52, 1.12), 0.13), ((0, -0.62, 1.2), 0.13), ((0, -0.78, 1.12), 0.09), ((0, -0.835, 1.09), 0.070), ((-0.07, -0.55, 1.35), 0.034), ((0.07, -0.55, 1.35), 0.034), ((-0.075, -0.56, 1.395), 0.018), ((0.075, -0.56, 1.395), 0.018)], fur, 0.028))
    leather, crimson = mat("weave_bridle", (0.36, 0.14, 0.10)), mat("painted_red2", (0.70, 0.16, 0.14))
    mane, pale = mat("felt_mane", (0.40, 0.22, 0.14)), mat("felt_mane2", (0.56, 0.33, 0.20))

    def flank(m: int, y: float, z: float):
        return Vector((m * 3, y, z)), Vector((-m, 0, 0))
    for m in (-1, 1):
        for y, out in ((-0.32, -0.16), (0.34, 0.16)):
            k.tube([(m * 0.10, y * 0.92, 0.70), (m * 0.135, y + out * 0.35, 0.56), (m * 0.17, y + out, 0.40), (m * 0.188, y + out * 1.2, 0.28), (m * 0.2, y + out * 1.4, 0.16)], [0.105, 0.086, 0.052, 0.050, 0.046], fur, 20)
            k.ball(0.056, (m * 0.17, y + out, 0.40), fur, segments=16)
            k.lathe([(0, 0.045), (0.050, 0.045), (0.062, 0.0), (0.066, -0.040), (0, -0.040)], (m * 0.2, y + out * 1.45, 0.125), ink(), segments=22)
            for i in range(9):  # feathers over the hoof
                a = i / 9 * 2 * PI
                k.tube([(m * 0.2 + math.cos(a) * 0.044, y + out * 1.42 + math.sin(a) * 0.044, 0.215), (m * 0.2 + math.cos(a) * 0.064, y + out * 1.44 + math.sin(a) * 0.064, 0.150)], [0.013, 0.004], pale, 6)
        rocker = [(m * 0.2, -0.90, 0.260), (m * 0.2, -0.84, 0.205), (m * 0.2, -0.66, 0.118), (m * 0.2, -0.44, 0.062), (m * 0.2, -0.2, 0.036), (m * 0.2, 0, 0.030), (m * 0.2, 0.2, 0.036), (m * 0.2, 0.44, 0.062), (m * 0.2, 0.66, 0.118), (m * 0.2, 0.84, 0.205), (m * 0.2, 0.90, 0.260)]
        k.tube(rocker, [0.022] + [0.033] * 9 + [0.022], crimson, 14)
        k.tube([(m * 0.231, p[1], p[2]) for p in rocker[1:-1]], 0.007, mat("painted_yellow", MUSTARD), 6)
        for y in (-0.90, 0.90):
            k.lathe([(0, 0.022), (0.030, 0.020), (0.036, 0.0), (0.030, -0.020), (0, -0.022)], (m * 0.2, y, 0.268), mat("painted_yellow", MUSTARD), (0, PI / 2, 0), 18)
        # Dapples, an eye that follows you, and a bit it never stops chewing
        for i in range(17):
            y, z = 0.42 - (i % 6) * 0.135 + 0.03 * math.sin(i * 4), 0.68 + (i // 6) * 0.085 + 0.02 * math.sin(i * 7)
            r = 0.020 + 0.012 * ((i * 5) % 4) / 3
            if -0.16 < y < 0.20 and z > 0.76:
                continue  # under the saddle cloth
            k.sew(hide, lambda u, v, m=m, y=y, z=z, r=r: flank(m, y + r * (0.15 + 0.85 * v) * math.cos(u * 2 * PI), z + r * (0.15 + 0.85 * v) * math.sin(u * 2 * PI)), mat("felt_dapple", (0.62, 0.56, 0.52)), None, 0.0025, 12, 0)
        eye = hide.at(flank(m, -0.670, 1.225), -0.012)
        k.ball(0.036, eye, mat("plain_eye", (0.95, 0.93, 0.86), 0.18), segments=22)
        k.ball(0.022, eye + Vector((m * 0.0195, -0.004, -0.002)), ink(), segments=16)
        k.ball(0.040, eye + Vector((-m * 0.002, 0.002, 0.010)), fur, (0.95, 1, 0.75), (0, m * -0.35, 0), segments=18)
        k.ball(0.014, hide.at(flank(m, -0.862, 1.120), 0.0), ink(), (0.4, 1, 0.8), segments=12)
        k.path(hide, [flank(m, y, z) for y, z in ((-0.900, 1.065), (-0.875, 1.055), (-0.845, 1.052), (-0.815, 1.056))], 0.005, ink(), 0.001)
        k.path(hide, [flank(m, y, z) for y, z in ((-0.800, 1.190), (-0.795, 1.150), (-0.790, 1.110), (-0.785, 1.060))], 0.011, leather, 0.004, 8)
        k.path(hide, [flank(m, y, z) for y, z in ((-0.790, 1.110), (-0.730, 1.135), (-0.660, 1.150), (-0.590, 1.180), (-0.530, 1.250), (-0.515, 1.300))], 0.011, leather, 0.004, 8)
        bit = hide.at(flank(m, -0.788, 1.090), 0.012)
        k.ring(0.028, 0.006, bit, brass(), (0, PI / 2, 0))
        k.tube([bit, bit + Vector((m * 0.045, 0.14, -0.040)), (m * 0.150, -0.44, 1.02), (m * 0.085, -0.22, 1.035), (m * 0.030, -0.13, 1.055)], 0.008, leather, 8)
        k.ball(0.024, (m * 0.076, -0.572, 1.372), mat("felt_ear", (0.86, 0.52, 0.42)), (0.5, 0.35, 1.4), segments=12)
        k.tube([(m * 0.190, 0.02, 0.900), (m * 0.232, 0.01, 0.76), (m * 0.240, 0.0, 0.625)], 0.009, leather, 8)  # stirrups
        k.tube([(m * 0.242, -0.040, 0.545), (m * 0.242, -0.036, 0.590), (m * 0.241, 0.0, 0.625), (m * 0.242, 0.036, 0.590), (m * 0.242, 0.040, 0.545), (m * 0.242, -0.040, 0.545)], 0.008, brass(), 8)
    for y in (-0.35, 0.35):
        k.lathe([(0, -0.205), (0.018, -0.205), (0.024, -0.12), (0.034, 0), (0.024, 0.12), (0.018, 0.205), (0, 0.205)], (0, y, 0.095), crimson, (0, PI / 2, 0), 18)
    for i in range(30):  # a mane somebody used to plait
        t = i / 29
        root = Vector((0.006 * math.sin(i * 3), -0.515 + 0.02 * t + 0.225 * t * t, 1.375 - 0.36 * t))
        m = -1 if i % 3 == 0 else 1
        k.tube([root + Vector((0, 0.045, 0.020)), root + Vector((m * 0.060, 0.070, 0.010)), root + Vector((m * 0.118, 0.055 + 0.012 * math.sin(i), -0.070)), root + Vector((m * 0.132, 0.030 + 0.02 * math.sin(i * 2), -0.150 - 0.03 * (i % 2)))], [0.017, 0.022, 0.017, 0.004], pale if i % 4 == 1 else mane, 8)
    for i in range(7):  # a fringe
        x = (i - 3) * 0.014
        k.tube([(x, -0.545, 1.350), (x * 1.6, -0.625, 1.345), (x * 1.9, -0.690, 1.295 - 0.01 * (i % 2))], [0.015, 0.016, 0.003], pale if i % 3 == 1 else mane, 8)
    for i in range(16):
        a = i * 2.4
        dx, dz = math.cos(a) * 0.034, math.sin(a) * 0.026
        k.tube([(dx * 0.5, 0.485, 0.880 + dz * 0.5), (dx, 0.60, 0.880 + dz), (dx * 1.5, 0.700, 0.770 + dz), (dx * 1.3, 0.735, 0.620 + dz), (dx * 0.7, 0.715, 0.480 - 0.03 * (i % 3))], [0.016, 0.022, 0.022, 0.017, 0.004], pale if i % 4 == 1 else mane, 8)
    plush = mat("velvet_saddle", (0.70, 0.14, 0.16))
    k.sew(hide, lambda u, v: (lambda d: (Vector((0, -0.165 + v * 0.37, 0.76)) - d * 3, d))(Vector((-math.sin((u - 0.5) * 3.5), 0, -math.cos((u - 0.5) * 3.5)))), plush, mat("plain_thread", (0.95, 0.80, 0.46), 0.8), 0.012, 20, 0.009)
    seat = k.blob([((0, 0.02, 0.965), 0.060), ((0, 0.10, 0.985), 0.066), ((0, 0.155, 1.015), 0.040), ((-0.065, 0.06, 0.945), 0.055), ((0.065, 0.06, 0.945), 0.055), ((0, -0.075, 0.985), 0.034), ((0, -0.105, 1.025), 0.026)], leather, 0.018)
    k.stitch([Skin(seat).at(above(math.cos(a) * 0.055, 0.045 + math.sin(a) * 0.075), 0.001) for a in (i / 24 * 2 * PI for i in range(25))], mat("plain_thread", (0.95, 0.80, 0.46), 0.8))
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
    tape, twine = mat("paper_tape", (0.80, 0.62, 0.36)), mat("weave_twine", (0.72, 0.56, 0.34))
    for y in (-0.4325, 0.4325):
        k.box((0.075, 0.004, 0.80), (0.26, y, 0.42), tape, bevel=0)
        k.tube([(-0.46, y, 0.24), (-0.2, y - 0.004 * (1 if y < 0 else -1), 0.238), (0.46, y, 0.24)], 0.007, twine, 8)
    for x in (-0.4525, 0.4525):
        k.box((0.004, 0.075, 0.80), (x, 0, 0.42), tape, bevel=0)
        k.tube([(x, -0.44, 0.24), (x, 0.44, 0.24)], 0.007, twine, 8)
    for i, tone in enumerate((TEAL, BRICK, MUSTARD)):  # it has been a long way round
        k.box((0.075, 0.004, 0.09), (-0.33 + i * 0.085, -0.4325, 0.745 - 0.008 * i), mat("paper_dial", (1.0, 0.97, 0.88)), (0, 0.10 * (i - 1), 0), 0)
        k.box((0.058, 0.006, 0.072), (-0.33 + i * 0.085, -0.4325, 0.745 - 0.008 * i), mat(f"painted_candle{(0, 2, 1)[i]}", tone), (0, 0.10 * (i - 1), 0), 0)
    k.tube([(-0.05, -0.440, 0.24), (-0.09, -0.452, 0.275), (-0.12, -0.448, 0.245), (-0.05, -0.446, 0.238), (0.02, -0.448, 0.245), (-0.01, -0.452, 0.275), (-0.05, -0.440, 0.24)], 0.007, twine, 8)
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
    for i, root in enumerate(k.things.values()):
        root.location.x = i * 10
        for obj in root.children_recursive:
            if obj.type == "MESH":
                layer = obj.data.color_attributes.new("shade", "FLOAT_COLOR", "POINT")
                obj.data.color_attributes.active_color = layer
                if "glass" in obj.data.materials[0].name and len(obj.data.materials) == 1:
                    # Lets light through, so it neither gives shade nor has any.
                    layer.data.foreach_set("color", [1.0] * 4 * len(layer.data))
                    obj.hide_render = True
                    continue
                obj.select_set(True)
                bpy.context.view_layer.objects.active = obj
    s._refresh()
    bpy.ops.object.bake(type="AO")
    for root in k.things.values():
        root.location.x = 0
    s._refresh()


def main() -> None:
    for build in (mover, lodger, tools, memories, props):
        build()
    for root in k.things.values():
        s.consolidate(root)
        for obj in root.children_recursive:
            if obj.type == "MESH":
                s.box_uv(obj)
    shade_ao()
    s.export(s.MODELS / "cast.glb", list(k.things.values()))
    (s.MODELS / "cast.json").write_bytes((json.dumps(k.physics, separators=(",", ":")) + "\n").encode())
    print("[cast]", len(k.things), "things", sum(len(o.data.polygons) for o in bpy.data.objects if o.type == "MESH"), "faces")


if __name__ == "__main__":
    main()
