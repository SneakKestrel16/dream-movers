"""Paints every tileable surface of the dream: albedo, normal and roughness, all seamless.

Usage: .venv/Scripts/python tools/textures.py [name ...]

Writes public/assets/textures/<name>_{a,n,r}.webp for the game and PNG copies of the albedo in
build/textures/ for Blender, which needs the colours for bounced light. Tints come from the
material colour, so neutral surfaces are painted near white. Tile sizes in metres live in SIZES
and are written to src/render/surfaces.json, the one place the game and Blender both read.
"""

import json
import os
import sys
from collections.abc import Callable
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy import ndimage

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "public" / "assets" / "textures"
BUILD = ROOT / "build" / "textures"
N = 1024

Arr = np.ndarray
# albedo (H, W, 3) in sRGB 0..1, height (H, W) in units where 1 is `relief`, roughness (H, W)
Surface = tuple[Arr, Arr, Arr, float]

rng = np.random.default_rng(7)


def noise(low: float, high: float, slope: float = 1.0) -> Arr:
    """Seamless noise with waves from low to high cycles per tile, scaled to 0..1."""
    f = np.fft.fftfreq(N) * N
    r = np.hypot(*np.meshgrid(f, f))
    keep = (r >= low) & (r <= high)
    amp = np.where(keep, 1.0 / np.maximum(r, 1) ** slope, 0)
    field = np.fft.ifft2(np.fft.fft2(rng.normal(size=(N, N))) * amp).real
    field = (field - field.mean()) / (field.std() + 1e-9)
    return np.clip(field * 0.22 + 0.5, 0, 1)


def blur(a: Arr, sigma: float) -> Arr:
    return ndimage.gaussian_filter(a, sigma, mode="wrap")


def smooth(a: float, b: float, x: Arr) -> Arr:
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def rgb(*c: float) -> Arr:
    return np.array(c, dtype=float)


def mix(a: Arr, b: Arr, t: Arr) -> Arr:
    return a + (b - a) * t[..., None]


def grey(v: Arr) -> Arr:
    return np.repeat(v[..., None], 3, axis=2)


def strokes(
    count: int, length: tuple[float, float], width: int, bend: float, angle: Callable[[], float]
) -> Arr:
    """Many short curved hairs, wrapped round the edges; later hairs lie on top."""
    s = 2
    img = Image.new("L", (N * s, N * s), 90)
    draw = ImageDraw.Draw(img)
    for _ in range(count):
        x, y = rng.uniform(0, N * s, 2)
        a, ln = angle(), rng.uniform(*length) * s
        turn = rng.normal(0, bend)
        pts = [(x, y)]
        for _ in range(6):
            x, y = x + np.cos(a) * ln / 6, y + np.sin(a) * ln / 6
            a += turn / 6
            pts.append((x, y))
        shade = int(np.clip(rng.normal(150, 42), 20, 255))
        for ox in (-N * s, 0, N * s):
            for oy in (-N * s, 0, N * s):
                moved = [(px + ox, py + oy) for px, py in pts]
                if any(-20 < px < N * s + 20 and -20 < py < N * s + 20 for px, py in moved):
                    draw.line(moved, fill=shade, width=width)
    return np.asarray(img.resize((N, N), Image.Resampling.LANCZOS), dtype=float) / 255


def cells(nx: int, ny: int, gap: float, offset: float = 0.0) -> tuple[Arr, Arr]:
    """A grid of bricks: distance to the nearest edge in cells' short side, and a cell number."""
    v, u = np.meshgrid(np.arange(N) / N * ny, np.arange(N) / N * nx, indexing="ij")
    row = np.floor(v)
    u = u + offset * (row % 2)
    col = np.floor(u) % nx
    fu, fv = u - np.floor(u), v - row
    edge = np.minimum(np.minimum(fu, 1 - fu) * ny / nx, np.minimum(fv, 1 - fv))
    return smooth(0, gap, edge), row * nx + col


def felt() -> Surface:
    hair = strokes(26000, (18, 60), 2, 2.4, lambda: rng.uniform(0, 6.28))
    pill = noise(6, 40, 0.8)
    h = hair * 0.75 + pill * 0.5
    a = 0.74 + 0.30 * (hair - 0.5) + 0.12 * (pill - 0.5)
    return grey(a), h, 0.93 + 0 * h, 7.0


def weave() -> Surface:
    k = 64
    y, x = np.mgrid[0:N, 0:N] / N * k
    over = (np.floor(x) + np.floor(y)) % 2
    warp = np.abs(np.sin(np.pi * x)) ** 0.7
    weft = np.abs(np.sin(np.pi * y)) ** 0.7
    h = np.where(over > 0, warp * (0.6 + 0.4 * weft), weft * (0.6 + 0.4 * warp))
    slub = noise(3, 90, 0.6)
    a = 0.62 + 0.26 * h + 0.18 * (slub - 0.5)
    return grey(a), h * 0.8 + slub * 0.4, 0.88 + 0 * h, 6.0


def velvet() -> Surface:
    nap = strokes(15000, (10, 30), 2, 0.4, lambda: rng.normal(1.57, 0.25))
    crush = noise(1, 9, 1.2)
    a = 0.62 + 0.34 * (crush - 0.5) + 0.18 * (nap - 0.5)
    return grey(a), nap * 0.4 + crush * 0.9, 0.72 + 0.2 * crush, 5.0


def carpet() -> Surface:
    """A worn hotel carpet: nested ogees with a closed eye in each."""
    s, k = 2, 4
    img = Image.new("L", (N * s, N * s), 0)
    d = ImageDraw.Draw(img)
    cell = N * s // k
    for i in range(-1, k + 1):
        for j in range(-1, k * 2 + 1):
            cx, cy = (i + 0.5 * (j % 2)) * cell + cell / 2, j * cell / 2 + cell / 4
            for scale, shade in ((0.49, 255), (0.40, 0), (0.33, 140), (0.25, 0)):
                w, h = cell * scale, cell * scale * 1.02
                pts = []
                for q in range(48):
                    t = q / 48 * 2 * np.pi
                    r = 0.72 + 0.28 * np.abs(np.cos(t * 1.0)) ** 3 + 0.28 * np.abs(np.sin(t)) ** 5
                    pts.append((cx + np.cos(t) * w * r * 0.98, cy + np.sin(t) * h * r * 0.98))
                d.polygon(pts, fill=shade)
            d.arc((cx - 60, cy - 60, cx + 60, cy + 40), 20, 160, fill=255, width=14)
            for lash in (40, 65, 90, 115, 140):
                t = np.radians(lash)
                x0, y0 = cx + np.cos(t) * 60, cy - 10 + np.sin(t) * 50
                d.line((x0, y0, x0 + np.cos(t) * 26, y0 + np.sin(t) * 26), fill=255, width=9)
    p = np.asarray(img.resize((N, N), Image.Resampling.LANCZOS), dtype=float) / 255
    tuft = strokes(24000, (5, 12), 3, 0.5, lambda: rng.uniform(0, 6.28))
    wear = noise(1, 8, 1.1)
    a = mix(np.full((N, N, 3), rgb(0.34, 0.09, 0.13)), rgb(0.78, 0.52, 0.24), p * 0.9)
    a = a * (0.62 + 0.62 * tuft)[..., None] * (0.8 + 0.4 * wear)[..., None]
    return a, tuft * 0.8 + p * 0.25, 0.95 + 0 * p, 6.0


def boards() -> Surface:
    body, num = cells(2, 7, 0.028, 0.5)
    r = np.random.default_rng(3).uniform(0, 1, 64)
    tone = r[num.astype(int)]
    y, x = np.mgrid[0:N, 0:N] / N
    warp = noise(1, 6, 1.4) - 0.5
    phase = y * 7 * 9 + warp * 10 + tone * 40 + np.sin(x * 2 * np.pi) * 0.8
    grain = 0.5 + 0.5 * np.sin(phase * 2 * np.pi * 0.5)
    fine = ndimage.gaussian_filter1d(noise(60, 480, 0.3), 14, axis=1, mode="wrap")
    fine = (fine - fine.mean()) / fine.std() * 0.2 + 0.5
    scuffs = smooth(0.62, 0.8, noise(4, 60, 1.0))
    v = 0.50 + 0.17 * (grain - 0.5) + 0.32 * (fine - 0.5) + 0.26 * (tone - 0.5)
    a = mix(np.full((N, N, 3), rgb(0.36, 0.22, 0.14)), rgb(0.86, 0.62, 0.42), np.clip(v, 0, 1))
    a = mix(a, rgb(0.72, 0.6, 0.48), scuffs * 0.22)
    a *= (0.25 + 0.75 * body)[..., None]
    h = body * 1.1 + grain * 0.10 + fine * 0.22 + tone * 0.18
    rough = 0.52 + 0.22 * fine + 0.2 * scuffs + 0.2 * (1 - body)
    return a, h, rough, 9.0


def painted() -> Surface:
    """Thick paint over wood, brushed on by hand and chipped."""
    brush = ndimage.gaussian_filter1d(noise(30, 500, 0.2), 30, axis=1, mode="wrap")
    brush = (brush - brush.mean()) / brush.std() * 0.2 + 0.5
    lump = noise(2, 14, 1.0)
    chips = smooth(0.80, 0.815, noise(5, 90, 0.95))
    a = grey(0.80 + 0.13 * (brush - 0.5) + 0.12 * (lump - 0.5))
    a = mix(a, rgb(0.42, 0.29, 0.2), chips * 0.8)
    h = brush * 0.35 + lump * 0.5 - chips * 0.35
    return a, h, 0.46 + 0.16 * brush + 0.35 * chips, 7.0


def plaster() -> Surface:
    lump, fine = noise(2, 30, 1.1), noise(40, 300, 0.7)
    crack = np.abs(noise(2, 40, 1.5) - 0.5)
    line = 1 - smooth(0.0, 0.006, crack)
    line *= smooth(0.52, 0.66, noise(1, 5, 1.0))
    stain = noise(1, 7, 1.4)
    a = 0.80 + 0.10 * (lump - 0.5) + 0.05 * (fine - 0.5) + 0.20 * (stain - 0.5) - 0.3 * line
    return grey(a), lump * 0.7 + fine * 0.18 - line * 0.7, 0.86 + 0.1 * fine, 7.0


def damask() -> Surface:
    """Faded wallpaper: moths and crescent moons on stripes."""
    s = 2
    img = Image.new("L", (N * s, N * s), 0)
    d = ImageDraw.Draw(img)
    for i in range(-1, 5):
        for j in range(-1, 5):
            cx, cy = (i + 0.5) * N * s / 4, (j + 0.5 * (i % 2) + 0.25) * N * s / 4
            if (i + j) % 2:
                d.ellipse((cx - 92, cy - 92, cx + 92, cy + 92), fill=230)
                d.ellipse((cx - 52, cy - 104, cx + 116, cy + 64), fill=0)
                for k in range(3):
                    q = 11 - k * 2
                    sx, sy = cx + 40 + k * 26, cy - 30 + k * 34
                    d.polygon([(sx, sy - q * 2), (sx + q * 0.6, sy), (sx, sy + q * 2), (sx - q * 0.6, sy)], fill=230)
                    d.polygon([(sx - q * 2, sy), (sx, sy - q * 0.6), (sx + q * 2, sy), (sx, sy + q * 0.6)], fill=230)
            else:
                for m in (-1, 1):
                    d.polygon([(cx, cy - 14), (cx + m * 130, cy - 88), (cx + m * 108, cy + 8), (cx + m * 22, cy + 34)], fill=205)
                    d.polygon([(cx + m * 8, cy + 14), (cx + m * 92, cy + 22), (cx + m * 60, cy + 92), (cx + m * 14, cy + 54)], fill=205)
                    d.ellipse((cx + m * 72 - 18, cy - 48, cx + m * 72 + 18, cy - 12), fill=30)
                    d.arc((cx + (0 if m > 0 else -70), cy - 118, cx + (70 if m > 0 else 0), cy - 30), 180 if m > 0 else 270, 270 if m > 0 else 360, fill=205, width=7)
                d.ellipse((cx - 15, cy - 50, cx + 15, cy + 82), fill=255)
    p = np.asarray(img.resize((N, N), Image.Resampling.LANCZOS), dtype=float) / 255
    x = np.mgrid[0:N, 0:N][1] / N
    stripe = smooth(-0.1, 0.1, np.sin(x * 2 * np.pi * 8))
    paper, stain = noise(80, 500, 0.2), noise(1, 9, 1.3)
    worn = smooth(0.4, 0.72, noise(3, 70, 0.8))
    v = 0.60 + 0.09 * stripe + 0.05 * (paper - 0.5) + 0.26 * p * (0.45 + 0.55 * worn)
    a = grey(v * (0.80 + 0.4 * stain)) * np.where(p[..., None] > 0.4, rgb(1.0, 0.93, 0.78), rgb(1, 1, 1))
    return a, p * 0.30 + paper * 0.12 + noise(1, 12, 1.2) * 0.5, 0.78 - 0.24 * p, 4.0


def tiles() -> Surface:
    body, num = cells(6, 6, 0.05)
    r = np.random.default_rng(5).uniform(0, 1, (64, 3))
    tone = r[num.astype(int)]
    y, x = np.mgrid[0:N, 0:N] / N * 6
    tilt = (tone[..., 0] - 0.5) * (x % 1 - 0.5) + (tone[..., 1] - 0.5) * (y % 1 - 0.5)
    grime = noise(2, 50, 1.0)
    craze = 1 - smooth(0.0, 0.004, np.abs(noise(12, 60, 1.0) - 0.5))
    a = 0.84 + 0.10 * (tone[..., 2] - 0.5) - 0.06 * craze * smooth(0.5, 0.7, noise(1, 6, 1.0))
    a = mix(grey(a), rgb(0.40, 0.36, 0.30), 1 - body)
    a = a * (0.86 + 0.28 * grime)[..., None]
    return a, body * 0.9 + tilt * 0.8 + 0.06 * grime, 0.16 + 0.62 * (1 - body) + 0.22 * smooth(0.55, 0.8, grime), 8.0


def lino() -> Surface:
    y, x = np.mgrid[0:N, 0:N] / N * 4
    check = (np.floor(x) + np.floor(y)) % 2
    edge = np.minimum(np.minimum(x % 1, 1 - x % 1), np.minimum(y % 1, 1 - y % 1))
    gap = smooth(0, 0.014, edge)
    marble = np.abs(noise(2, 40, 1.4) - 0.5) * 4
    scuff = smooth(0.6, 0.78, noise(5, 80, 0.8))
    a = mix(np.full((N, N, 3), rgb(0.16, 0.19, 0.20)), rgb(0.86, 0.82, 0.70), check)
    a = a * (0.82 + 0.2 * np.clip(marble, 0, 1))[..., None] * (0.35 + 0.65 * gap)[..., None]
    a = mix(a, rgb(0.5, 0.47, 0.42), scuff * 0.25)
    return a, gap * 0.8 + 0.15 * noise(2, 12, 1.0), 0.28 + 0.4 * scuff + 0.3 * (1 - gap), 6.0


def gum() -> Surface:
    """Wet pink flesh: soft lumps with fine veins."""
    lump, fine = noise(3, 16, 0.9), noise(30, 160, 1.0)
    vein = 1 - smooth(0.0, 0.022, np.abs(noise(3, 26, 1.4) - 0.5))
    a = mix(np.full((N, N, 3), rgb(0.86, 0.46, 0.47)), rgb(0.96, 0.66, 0.62), lump)
    a = mix(a, rgb(0.62, 0.16, 0.26), blur(vein, 1.6) * 0.5)
    return a, lump * 1.5 + fine * 0.25 + blur(vein, 3) * 0.3, 0.24 + 0.2 * fine, 11.0


def metal() -> Surface:
    scratch = ndimage.gaussian_filter1d(noise(100, 500, 0.1), 26, axis=1, mode="wrap")
    scratch = (scratch - scratch.mean()) / scratch.std() * 0.2 + 0.5
    patch, dent = noise(2, 50, 1.1), noise(2, 9, 1.0)
    rust = smooth(0.74, 0.88, noise(3, 90, 0.9))
    a = grey(0.80 + 0.12 * (patch - 0.5) + 0.1 * (scratch - 0.5))
    a = mix(a, rgb(0.42, 0.24, 0.14), rust * 0.6)
    return a, scratch * 0.12 + dent * 0.6 + rust * 0.2, 0.34 + 0.22 * patch + 0.4 * rust, 5.0


def card() -> Surface:
    y = np.mgrid[0:N, 0:N][0] / N
    flute = 0.5 + 0.5 * np.sin(y * 2 * np.pi * 70)
    fibre = strokes(6000, (8, 26), 2, 1.0, lambda: rng.uniform(0, 6.28))
    crease, stain = noise(2, 20, 1.1), noise(1, 12, 1.2)
    v = 0.72 + 0.07 * (flute - 0.5) + 0.14 * (fibre - 0.5) + 0.2 * (stain - 0.5)
    a = grey(v) * rgb(1.0, 0.77, 0.53)
    return a, flute * 0.12 + fibre * 0.12 + crease * 0.7, 0.86 + 0 * v, 5.0


def paper() -> Surface:
    fibre, crease = noise(60, 400, 0.4), noise(2, 24, 1.4)
    fold = np.abs(crease - 0.5)
    a = grey(0.90 + 0.07 * (fibre - 0.5) - 0.07 * (1 - smooth(0, 0.02, fold))) * rgb(1, 0.965, 0.89)
    return a, crease * 0.7 + fibre * 0.12, 0.84 + 0 * fibre, 4.0


def slate() -> Surface:
    """A blackboard nobody ever wipes properly."""
    img = Image.new("L", (N, N), 0)
    d = ImageDraw.Draw(img)
    for _ in range(90):
        x, y = rng.uniform(0, N, 2)
        w, h = rng.uniform(60, 260), rng.uniform(-26, 26)
        for ox in (-N, 0, N):
            for oy in (-N, 0, N):
                d.arc((x + ox, y + oy, x + ox + w, y + oy + 40 + abs(h)), 180, 360, fill=int(rng.uniform(30, 150)), width=int(rng.uniform(8, 30)))
    wipe = blur(np.asarray(img.filter(ImageFilter.GaussianBlur(3)), dtype=float) / 255, 2)
    dust = noise(3, 300, 0.6)
    v = 0.60 + 0.42 * wipe * (0.4 + dust) + 0.2 * (dust - 0.5)
    return grey(v), dust * 0.15 + wipe * 0.08, 0.8 + 0.15 * wipe, 3.0


SURFACES: dict[str, tuple[Callable[[], Surface], float]] = {
    # name: (painter, tile size in metres)
    "felt": (felt, 0.55),
    "weave": (weave, 0.5),
    "velvet": (velvet, 1.2),
    "carpet": (carpet, 2.4),
    "boards": (boards, 2.2),
    "painted": (painted, 1.6),
    "plaster": (plaster, 3.2),
    "damask": (damask, 2.4),
    "tiles": (tiles, 1.8),
    "lino": (lino, 3.2),
    "gum": (gum, 2.6),
    "metal": (metal, 1.2),
    "card": (card, 1.0),
    "paper": (paper, 0.8),
    "slate": (slate, 2.4),
}


def save(name: str) -> str:
    global rng
    rng = np.random.default_rng(list(name.encode()))  # its own, so order and workers do not matter
    albedo, height, rough, relief = SURFACES[name][0]()
    height = height * relief
    dx = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) / 2
    dy = (np.roll(height, -1, 0) - np.roll(height, 1, 0)) / 2
    normal = np.dstack([-dx, dy, np.ones_like(dx)])  # +Y up in the texture, as in glTF
    normal /= np.linalg.norm(normal, axis=2, keepdims=True)

    def write(arr: Arr, suffix: str, quality: int) -> None:
        img = Image.fromarray((np.clip(arr, 0, 1) * 255 + 0.5).astype(np.uint8))
        img.save(OUT / f"{name}_{suffix}.webp", quality=quality, method=6)

    write(albedo, "a", 88)
    write(normal * 0.5 + 0.5, "n", 92)
    write(grey(rough), "r", 80)
    small = Image.fromarray((np.clip(albedo, 0, 1) * 255).astype(np.uint8)).resize((512, 512))
    small.save(BUILD / f"{name}.png")
    return f"{name}: slope {np.hypot(dx, dy).mean():.2f}, albedo {albedo.mean():.2f}"


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    BUILD.mkdir(parents=True, exist_ok=True)
    # Half the cores, so the computer stays usable meanwhile.
    with ProcessPoolExecutor(max(1, (os.cpu_count() or 2) // 2)) as pool:
        for line in pool.map(save, sys.argv[1:] or SURFACES):
            print(line)
    sizes = {name: size for name, (_, size) in SURFACES.items()}
    text = json.dumps(sizes, indent=2) + "\n"
    (ROOT / "src" / "render" / "surfaces.json").write_text(text, newline="\n")


if __name__ == "__main__":
    main()
