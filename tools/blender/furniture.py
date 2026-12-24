"""Pieces that rooms share. Each builds round the origin, standing on z = 0 and facing -Y."""

import math

from kit import Kit
from shapes import mat

INK = (0.07, 0.06, 0.08)
CREAM = (0.93, 0.86, 0.70)
TEAL = (0.20, 0.47, 0.47)
MUSTARD = (0.88, 0.62, 0.18)
PLUM = (0.38, 0.16, 0.32)
BRICK = (0.72, 0.28, 0.20)
MOSS = (0.38, 0.45, 0.24)
SKIN = (0.93, 0.68, 0.55)
WALNUT = (0.55, 0.36, 0.28)
BRASS = (0.92, 0.70, 0.34)


def brass():
    return mat("metal_brass", BRASS, 0.3, 1.0)


def iron():
    return mat("metal_iron", (0.24, 0.24, 0.27), 0.5, 0.8)


def ink():
    return mat("plain_ink", INK, 0.35)


def chair(k: Kit, seat=(0.55, 0.36, 0.2), name="pine") -> None:
    wood = mat(f"painted_{name}", seat)
    k.box((0.48, 0.46, 0.05), (0, 0, 0.46), wood, bevel=0.02)
    for x in (-0.19, 0.19):
        for y in (-0.18, 0.18):
            k.cyl(0.018, 0.028, 0.46, (x * 1.08, y * 1.08, 0.23), wood, (y * 0.3, -x * 0.3, 0), segments=10)
        k.cyl(0.02, 0.026, 0.6, (x * 1.05, 0.23, 0.76), wood, (-0.1, 0, 0), segments=10)
    for z in (0.72, 0.86, 1.0):
        k.box((0.42, 0.025, 0.08), (0, 0.235 + (z - 0.5) * 0.09, z), wood, (-0.1, 0, 0.0), 0.012)
    k.block((0.48, 0.5, 0.48), (0, 0, 0.24))
    k.block((0.46, 0.08, 0.6), (0, 0.24, 0.78))


def clock(k: Kit, radius: float, hour: float, minute: float, rim=None, hands=True) -> None:
    """A wall clock standing on edge, its middle at z = radius."""
    face = mat("paper_dial", (1.0, 0.97, 0.88))
    k.cyl(radius, radius, radius * 0.22, (0, 0, radius), rim or brass(), (math.pi / 2, 0, 0), segments=48)
    k.cyl(radius * 0.88, radius * 0.88, radius * 0.24, (0, 0, radius), face, (math.pi / 2, 0, 0), segments=48)
    front = -radius * 0.125
    for i in range(12):
        a = i * math.pi / 6
        n = str(12 if i == 0 else i)
        k.text(n, radius * 0.24, (math.sin(a) * radius * 0.69, front, radius + math.cos(a) * radius * 0.69), ink())
    if hands:
        for turn, length, width in ((hour / 12, 0.46, 0.07), (minute / 60, 0.66, 0.045)):
            a = turn * 2 * math.pi
            mid = radius * length * 0.42
            k.box((radius * width, 0.012, radius * length), (math.sin(a) * mid, front - 0.012, radius + math.cos(a) * mid), ink(), (0, a, 0), 0.004)
    k.cyl(radius * 0.05, radius * 0.05, 0.03, (0, front - 0.02, radius), brass(), (math.pi / 2, 0, 0))


def window(k: Kit, w: float, h: float, name: str, color, calm: float, mare: float) -> None:
    """A curtained window with a glowing pane, its back against y = 0 and middle at z = 0."""
    frame = mat("painted_cream", CREAM)
    k.box((w, 0.04, h), (0, 0.0, 0), k.glow(name, color, calm, mare), bevel=0)
    for x in (-w / 2, 0, w / 2):
        k.box((0.09, 0.12, h + 0.1), (x, -0.04, 0), frame)
    for z in (-h / 2, h * 0.12, h / 2):
        k.box((w + 0.1, 0.11, 0.08), (0, -0.04, z), frame)
    k.box((w + 0.5, 0.3, 0.09), (0, -0.12, -h / 2 - 0.06), frame)


def curtain(k: Kit, w: float, h: float, cloth, folds: int = 6, depth: float = 0.09, gather: float = 0.0) -> None:
    """Hanging folds, their top edge at z = 0. gather pulls the middle in, as if tied."""

    def sheet(u: float, v: float):
        pinch = 1 - gather * math.exp(-(((v - 0.62) / 0.2) ** 2))
        x = (u - 0.5) * w * pinch
        fold = math.sin(u * folds * 2 * math.pi + math.sin(v * 5) * 0.5) * depth * (0.35 + 0.65 * v)
        return (x, fold + 0.02 * math.sin(u * 31), -v * h)

    k.surface(sheet, folds * 10, 14, [cloth], flip=True)


def shaded_lamp(k: Kit, stem: float, name: str, color, calm: float, mare: float, size: float = 1.0) -> None:
    k.lathe([(0, 0), (0.17 * size, 0), (0.17 * size, 0.03), (0.05 * size, 0.07), (0.03, 0.12), (0.03, stem)], (0, 0, 0), brass())
    k.lathe([(0.30 * size, 0), (0.17 * size, 0.34 * size), (0.165 * size, 0.34 * size), (0.29 * size, 0)], (0, 0, stem - 0.08 * size), k.glow(name, color, calm, mare))


def portrait(k: Kit, w: float, h: float, tone, eyes: bool = True) -> None:
    """A framed relative whose face has gone missing, middle at z = 0."""
    k.box((w, 0.03, h), (0, 0, 0), mat("paper_gloom", (0.36, 0.30, 0.24)), bevel=0)
    for x in (-w / 2, w / 2):
        k.box((0.1, 0.09, h + 0.16), (x, -0.02, 0), brass(), bevel=0.03)
    for z in (-h / 2, h / 2):
        k.box((w + 0.16, 0.09, 0.1), (0, -0.02, z), brass(), bevel=0.03)
    k.ball(0.5, (0, -0.02, -h * 0.42), mat("felt_coat", (0.2, 0.2, 0.26)), (w * 0.7, 0.08, h * 0.45))
    k.ball(0.5, (0, -0.03, h * 0.08), mat("felt_face", tone), (w * 0.42, 0.1, h * 0.46))
    if eyes:
        for x in (-1, 1):
            k.cyl(0.035, 0.035, 0.02, (x * w * 0.09, -0.085, h * 0.12), ink(), (math.pi / 2, 0, 0), segments=16)


def pipe(k: Kit, points, radius: float, metal=None) -> None:
    k.tube(points, radius, metal or brass(), 14)
    for a in points[1:-1]:
        k.ball(radius * 1.45, a, metal or brass(), segments=16)


def books(k: Kit, count: int, seed: int = 0) -> None:
    """A leaning stack of books."""
    tones = [BRICK, TEAL, MUSTARD, PLUM, MOSS, (0.2, 0.24, 0.4)]
    z = 0.0
    for i in range(count):
        t = 0.05 + 0.045 * k.rand.random()
        w, d, a = k.rand.uniform(0.3, 0.42), k.rand.uniform(0.22, 0.3), k.rand.uniform(-0.4, 0.4)
        c = (seed + i) % len(tones)
        x = k.rand.uniform(-0.03, 0.03)
        k.box((w - 0.02, d - 0.02, t * 0.7), (x, 0, z + t / 2), mat("paper_pages", (0.95, 0.9, 0.78)), (0, 0, a), 0)
        for q in (0.08, 0.92):
            k.box((w, d, t * 0.16), (x, 0, z + t * q), mat(f"weave_book{c}", tones[c]), (0, 0, a), 0.004)
        k.box((w, 0.02, t), (x + math.sin(a) * d / 2, -math.cos(a) * d / 2, z + t / 2), mat(f"weave_book{c}", tones[c]), (0, 0, a), 0.004)
        z += t
    k.block((0.4, 0.3, z), (0, 0, z / 2))


def puppet(k: Kit, body, tone, name: str, seated: bool = True, arm_up: bool = False):
    """A cloth pupil with button eyes. Returns the head's parts, for rooms that turn it."""
    cloth, skin = mat(f"felt_{name}", body), mat("felt_puppet", tone)
    base = 0.48 if seated else 0.62
    k.blob([((0, 0, base + 0.12), 0.17), ((0, 0, base + 0.38), 0.13)], cloth, 0.04)
    for x in (-1, 1):
        if seated:
            k.tube([(x * 0.09, -0.02, base + 0.05), (x * 0.1, -0.3, base + 0.04), (x * 0.1, -0.34, base - 0.26)], 0.055, cloth)
            k.ball(0.075, (x * 0.1, -0.38, base - 0.3), ink(), (1, 1.5, 0.7), segments=14)
        else:
            k.tube([(x * 0.08, 0, base + 0.05), (x * 0.09, 0, 0.08)], 0.055, cloth)
        up = arm_up and x > 0
        end = (x * 0.22, -0.06, base + 0.98) if up else (x * 0.2, -0.3, base + 0.24)
        k.tube([(x * 0.12, 0, base + 0.42), (x * 0.24, -0.04, base + (0.62 if up else 0.28)), end], 0.042, cloth)
        k.ball(0.055, end, skin, segments=14)
    head = [k.ball(0.19, (0, 0, base + 0.68), skin, (1, 0.95, 1.08))]
    for x in (-1, 1):
        head.append(k.cyl(0.034, 0.034, 0.02, (x * 0.075, -0.172, base + 0.71), ink(), (math.pi / 2, 0, 0), segments=18))
    head.append(k.tube([(-0.06, -0.166, base + 0.6), (0, -0.178, base + 0.585), (0.06, -0.166, base + 0.6)], 0.007, ink(), 6))
    k.block((0.34, 0.34, 1.0), (0, 0, base + 0.3))
    return head, (0, 0, base + 0.5)
