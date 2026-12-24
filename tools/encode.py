"""Turns raw light bakes (build/bake/*.npy) into what the game loads.

encode.py [room ...] writes public/assets/rooms/<room>_<mood>.webp, light divided by RANGE and
sRGB-encoded so the dark end keeps its steps, and adds the light probes to <room>.json.
"""

import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "build" / "bake"
ROOMS = ROOT / "public" / "assets" / "rooms"
RANGE = 4.0  # light above this clips; src/render/rooms.ts multiplies by the same number
MOODS = ("calm", "mare")


def srgb(x: np.ndarray) -> np.ndarray:
    return np.where(x <= 0.0031308, x * 12.92, 1.055 * np.maximum(x, 1e-9) ** (1 / 2.4) - 0.055)


def despeckle(light: np.ndarray) -> np.ndarray:
    """Pulls lone bright texels down to their neighbours and softens the leftover grain."""
    out = np.empty_like(light)
    for c in range(3):
        mid = ndimage.median_filter(light[..., c], size=3)
        out[..., c] = np.where(np.abs(light[..., c] - mid) > 0.08 * mid + 0.004, mid, light[..., c])
    return out


def probes(name: str) -> dict[str, list[float]]:
    found = {}
    for mood in MOODS:
        raw = np.load(RAW / f"{name}_{mood}_probe.npy")
        px = raw.shape[0] // 32
        faces = raw.reshape(32, px, 32, px, 3).mean(axis=(1, 3)).reshape(-1, 3)
        cube = faces[: 3 * 6 * 6 * 6].reshape(3, 6, 6, 6, 3)  # height, y, x, face, colour
        lit = cube.max(axis=(3, 4)) > 1e-4
        # Probes buried in furniture are black: borrow from the nearest one that sees light.
        nearest = ndimage.distance_transform_edt(~lit, return_distances=False, return_indices=True)
        cube = cube[tuple(nearest)]
        found[mood] = [round(float(v), 4) for v in cube.ravel()]
    return found


def main() -> None:
    names = sys.argv[1:] or sorted({p.name.rsplit("_", 1)[0] for p in RAW.glob("*_calm.npy")})
    for name in names:
        for mood in MOODS:
            light = np.load(RAW / f"{name}_{mood}.npy")[::-1]  # Blender's rows start at the bottom
            light = despeckle(light)
            img = Image.fromarray((srgb(np.clip(light / RANGE, 0, 1)) * 255 + 0.5).astype(np.uint8))
            img.save(ROOMS / f"{name}_{mood}.webp", quality=92, method=4)
            print(f"{name} {mood}: mean {light.mean():.3f}, 99.9% {np.quantile(light, 0.999):.2f}")
        path = ROOMS / f"{name}.json"
        info = json.loads(path.read_text())
        info["probes"] = probes(name)
        path.write_text(json.dumps(info, separators=(",", ":")) + "\n", newline="\n")


if __name__ == "__main__":
    main()
