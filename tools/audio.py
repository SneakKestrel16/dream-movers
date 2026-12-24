"""Makes every sound and all the music from arithmetic: .venv/Scripts/python tools/audio.py [name ...]

Each function below is one sound, named as the game asks for it; _0, _1 are variations. Loops are
written with their tail folded into their head, and with a little extra round both ends, because
AAC pads files: src/audio/sound.ts plays loops from PAD to PAD + length.
"""

import json
import os
import subprocess
import sys
from collections.abc import Callable
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from scipy.signal import butter, fftconvolve, sosfilt

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "public" / "assets" / "audio"
SR = 44100
PAD = 0.2
Arr = np.ndarray
rng = np.random.default_rng(0)


def t(s: float) -> Arr:
    return np.arange(int(s * SR)) / SR


def noise(s: float) -> Arr:
    return rng.normal(0, 0.35, int(s * SR))


def band(x: Arr, lo: float, hi: float, order: int = 2) -> Arr:
    if lo <= 0:
        return sosfilt(butter(order, hi, "low", fs=SR, output="sos"), x, axis=0)
    if hi >= SR / 2:
        return sosfilt(butter(order, lo, "high", fs=SR, output="sos"), x, axis=0)
    return sosfilt(butter(order, (lo, hi), "band", fs=SR, output="sos"), x, axis=0)


def decay(s: float, rate: float, attack: float = 0.002) -> Arr:
    x = t(s)
    return np.exp(-x * rate) * np.minimum(1, x / attack)


def sweep(f: Arr) -> Arr:
    """A phase that follows a changing frequency."""
    return 2 * np.pi * np.cumsum(f) / SR


def modes(s: float, freqs: list[float], rates: list[float], gains: list[float]) -> Arr:
    """A struck object: ringing partials that die at their own speeds."""
    x = t(s)
    return sum(g * np.sin(2 * np.pi * f * x + rng.uniform(0, 6)) * np.exp(-r * x) for f, r, g in zip(freqs, rates, gains, strict=True))


def mix(*parts: tuple[float, Arr]) -> Arr:
    """Parts placed at their start times."""
    end = max(int(a * SR) + len(p) for a, p in parts)
    out = np.zeros((end, 2) if any(p.ndim == 2 for _, p in parts) else end)
    for a, p in parts:
        i = int(a * SR)
        out[i : i + len(p)] += p[:, None] if p.ndim == 1 and out.ndim == 2 else p
    return out


def hall(x: Arr, size: float = 1.6, wet: float = 0.35, dark: float = 3500) -> Arr:
    """A soft room round a sound, different in each ear."""
    n = int(size * SR)
    env = np.exp(-np.arange(n) / SR * 6.9 / size)
    ears = []
    for _ in range(2):
        ir = band(rng.normal(size=n) * env, 120, dark)
        ir /= np.sqrt((ir**2).sum())
        ears.append(ir)
    dry = x if x.ndim == 2 else np.repeat(x[:, None], 2, 1)
    dry = np.vstack([dry, np.zeros((n, 2))])
    return dry * (1 - wet * 0.4) + np.column_stack([fftconvolve(dry[:, i], ears[i])[: len(dry)] for i in range(2)]) * wet


def drive(x: Arr, k: float) -> Arr:
    return np.tanh(x * k) / np.tanh(k)


def hz(note: float) -> float:
    return 440 * 2 ** ((note - 69) / 12)


# --- footsteps and knocks -----------------------------------------------------------------------
def step_wood() -> Arr:
    f = rng.uniform(95, 130)
    return modes(0.25, [f, f * 2.3, f * 4.1, f * 6.7], [28, 38, 60, 90], [0.8, 0.4, 0.2, 0.1]) + band(noise(0.25), 300, 2500) * decay(0.25, 70) * 0.7


def step_soft() -> Arr:
    return band(noise(0.22), 60, 700) * decay(0.22, 26, 0.008) * 1.6


def step_wet() -> Arr:
    n = 0.34
    drops = mix(*[(rng.uniform(0.02, 0.2), np.sin(sweep(np.linspace(f, f * 1.8, int(0.04 * SR)))) * decay(0.04, 70) * 0.25) for f in rng.uniform(500, 1500, 6)])
    return mix((0, band(noise(n), 350, 3800) * decay(n, 16, 0.02) * 0.9), (0, drops))


def step_gum() -> Arr:
    f = np.linspace(rng.uniform(260, 340), 110, int(0.16 * SR))
    return mix((0, np.sin(sweep(f)) * decay(0.16, 24, 0.012) * 0.5), (0, band(noise(0.16), 200, 1600) * decay(0.16, 30, 0.02)))


def honk() -> Arr:
    f = np.linspace(rng.uniform(640, 760), 520, int(0.17 * SR))
    x = np.sin(sweep(f)) + 0.6 * np.sin(sweep(f * 2.01)) + 0.4 * np.sin(sweep(f * 3.02))
    return drive(x * decay(0.17, 14, 0.012), 2.2) * 0.6


def splash() -> Arr:
    return hall(band(noise(0.7), 250, 5000) * decay(0.7, 7, 0.02) + band(noise(0.7), 60, 400) * decay(0.7, 9) * 1.5, 1.0, 0.3)


def bump_wood() -> Arr:
    f = rng.uniform(120, 190)
    return hall(modes(0.5, [f, f * 1.7, f * 2.9, f * 4.4, f * 7.1], [16, 20, 30, 44, 70], [1, 0.6, 0.45, 0.25, 0.15]) + band(noise(0.5), 200, 3500) * decay(0.5, 55) * 0.8, 0.8, 0.25)


def bump_heavy() -> Arr:
    f = np.linspace(95, 42, int(0.6 * SR))
    return hall(np.sin(sweep(f)) * decay(0.6, 8) * 1.4 + modes(0.6, [170, 283, 455, 712], [15, 20, 28, 40], [0.5, 0.4, 0.3, 0.2]) + band(noise(0.6), 100, 1800) * decay(0.6, 28), 1.2, 0.35)


def bump_glass() -> Arr:
    f = rng.uniform(1900, 2500)
    return hall(modes(0.9, [f, f * 1.53, f * 2.31, f * 3.07], [9, 12, 16, 24], [0.5, 0.35, 0.25, 0.15]), 0.9, 0.3, 8000)


def bump_metal() -> Arr:
    f = rng.uniform(420, 560)
    return hall(modes(1.0, [f, f * 1.48, f * 2.09, f * 2.94, f * 4.2], [6, 7, 9, 13, 20], [0.5, 0.4, 0.35, 0.25, 0.15]), 1.0, 0.3, 7000)


def bump_piano() -> Arr:
    """Every string at once, and the box they live in."""
    notes = rng.choice(np.arange(33, 80), 9, replace=False)
    strings = sum(pluck(hz(n), 2.4, 0.5) * rng.uniform(0.2, 0.5) for n in notes)
    return hall(mix((0, strings), (0, bump_heavy()[:, 0] * 0.7)), 2.2, 0.45)


def bump_spring() -> Arr:
    x = t(1.1)
    f = 210 + 150 * np.sin(2 * np.pi * (17 * x - 5 * x * x)) * np.exp(-3 * x)
    return hall(drive(np.sin(sweep(f)) * decay(1.1, 3.4), 1.6) * 0.7, 0.8, 0.25)


def bump_soft() -> Arr:
    return hall(band(noise(0.35), 50, 900) * decay(0.35, 15, 0.006) * 2, 0.6, 0.2)


def crack() -> Arr:
    """A piece of a memory flaking off."""
    bits = [(rng.uniform(0, 0.35), modes(0.3, [f, f * 1.41], [22, 30], [0.25, 0.15])) for f in rng.uniform(1500, 5200, 14)]
    return hall(mix(*bits), 1.4, 0.45, 8000)


# --- strings and boxes --------------------------------------------------------------------------
def pluck(f: float, s: float, bright: float = 0.5) -> Arr:
    """Karplus and Strong's string: a burst of noise going round and round."""
    n = int(SR / f)
    buf = band(rng.uniform(-1, 1, n + 64), 0, 1200 + 9000 * bright)[64:]
    total = int(s * SR)
    out = np.empty(total + n)
    out[:n] = buf
    keep = 0.5 ** (1 / (f * s * 0.28))
    for i in range(n, total + n, n - 1):
        j = min(i + n - 1, total + n)
        seg = out[i - n : j - n + 1]
        out[i:j] = keep * 0.5 * (seg[: j - i] + seg[1 : j - i + 1])
    return out[:total]


def tine(f: float, s: float = 2.2) -> Arr:
    """One tooth of a music box."""
    return modes(s, [f, f * 2.01, f * 5.41, f * 9.2], [2.6, 4.5, 11, 24], [0.5, 0.18, 0.10, 0.05]) + band(noise(s), 3000, 9000) * decay(s, 220) * 0.06


def pack() -> Arr:
    return hall(mix((0, step_soft() * 1.2), (0.08, tine(hz(79), 1.2)), (0.17, tine(hz(83), 1.2)), (0.26, tine(hz(86), 1.6))), 1.4, 0.35, 8000)


def quota() -> Arr:
    notes = [(0, 72), (0.14, 76), (0.28, 79), (0.42, 84), (0.42, 76), (0.42, 67), (0.8, 88)]
    return hall(mix(*[(a, tine(hz(n), 2.4)) for a, n in notes]), 2.2, 0.45, 8000)


def bell() -> Arr:
    return hall(modes(2.6, [880, 1762, 2410, 3520, 4790], [2, 2.8, 4, 6, 9], [0.5, 0.3, 0.2, 0.15, 0.08]), 1.8, 0.3, 9000)


def alarm() -> Arr:
    x = t(3.0)
    strike = (np.sin(2 * np.pi * 14 * x) > 0).astype(float)
    ring = band(np.repeat(rng.uniform(0.7, 1, 90), SR // 30)[: len(x)] * strike, 0, 300)
    tone = sum(g * np.sin(2 * np.pi * f * x) for f, g in ((1520, 0.5), (2310, 0.4), (3470, 0.3), (4890, 0.2)))
    return hall(tone * ring * np.minimum(1, (3.0 - x) * 6), 1.0, 0.25, 9000)


def tick() -> Arr:
    return modes(0.09, [1900, 3150, 5200], [90, 120, 160], [0.4, 0.3, 0.2]) + modes(0.09, [310], [70], [0.3])


def phone() -> Arr:
    x = t(1.9)
    on = (x < 0.55) | ((x > 0.75) & (x < 1.3))
    hammer = np.sin(2 * np.pi * 23 * x) > 0
    tone = sum(g * np.sin(2 * np.pi * f * x) for f, g in ((1180, 0.5), (1490, 0.4), (2790, 0.2)))
    return hall(tone * band((on & hammer).astype(float), 0, 200), 0.8, 0.25, 7000)


# --- tools --------------------------------------------------------------------------------------
def zap_shrink() -> Arr:
    x = t(0.8)
    f = 1500 * np.exp(-3.2 * x) + 120
    return hall(drive(np.sin(sweep(f) + 2.4 * np.sin(2 * np.pi * 38 * x)) * decay(0.8, 4, 0.01), 1.6) * 0.6, 0.9, 0.3)


def zap_grow() -> Arr:
    x = t(0.9)
    f = 90 * np.exp(2.3 * x)
    return hall(drive((np.sin(sweep(f)) + 0.4 * np.sin(sweep(f * 1.5))) * np.sin(np.pi * x / 0.9) ** 0.6, 2), 0.9, 0.3) * 0.7


def inflate() -> Arr:
    x = t(0.6)
    squeak = np.sin(sweep(700 + 900 * x + 60 * np.sin(2 * np.pi * 31 * x))) * 0.2
    return (band(noise(0.6), 900, 6000) * 0.8 + squeak) * np.sin(np.pi * np.minimum(1, x / 0.6)) ** 0.5


def pop() -> Arr:
    return hall(band(noise(0.18), 300, 7000) * decay(0.18, 60, 0.0005) * 2 + np.sin(sweep(np.linspace(520, 120, int(0.18 * SR)))) * decay(0.18, 30), 0.7, 0.25)


def gulp() -> Arr:
    f = np.concatenate([np.linspace(150, 340, int(0.16 * SR)), np.linspace(340, 80, int(0.2 * SR))])
    return hall(drive(np.sin(sweep(f)) * np.sin(np.pi * np.linspace(0, 1, len(f))) ** 0.5, 2) * 0.8, 0.5, 0.2)


def spit() -> Arr:
    f = np.linspace(110, 420, int(0.25 * SR))
    return mix((0, drive(np.sin(sweep(f)) * decay(0.25, 9), 2.5) * 0.6), (0.02, band(noise(0.35), 400, 5000) * decay(0.35, 12) * 0.9))


def grumble() -> Arr:
    """What a tool says when it has had enough."""
    x = t(0.75)
    f = 105 + 26 * np.sin(2 * np.pi * 5.5 * x) - 40 * x
    voice = drive(np.sin(sweep(f)) + 0.6 * np.sin(sweep(f * 2)) + 0.5 * np.sin(sweep(f * 3)), 3)
    return band(voice, 250, 900) * np.sin(np.pi * x / 0.75) ** 0.6 * 1.2 + band(voice, 1400, 2300) * 0.3 * np.sin(np.pi * x / 0.75)


def sorry() -> Arr:
    return murmur([(0.0, 300, 230), (0.16, 260, 190)], 0.8)


def murmur(parts: list[tuple[float, float, float]], tone: float = 1.0) -> Arr:
    """A felt person's voice: pitch glides through a small wooden mouth."""
    out = []
    for at, a, b in parts:
        s = 0.17
        f = np.linspace(a, b, int(s * SR)) * (1 + 0.02 * np.sin(2 * np.pi * 7 * t(s)))
        buzz = sum(np.sin(sweep(f * k)) / k for k in range(1, 9))
        vowel = band(buzz, 420 * tone, 950 * tone) + 0.5 * band(buzz, 1100 * tone, 1900 * tone)
        out.append((at, vowel * np.sin(np.pi * np.linspace(0, 1, len(f))) ** 0.7))
    return mix(*out) * 0.9


def hoy() -> Arr:
    a = rng.uniform(250, 330)
    return murmur([(0, a, a * 1.45), (0.14, a * 1.4, a * 0.9)])


def yelp() -> Arr:
    a = rng.uniform(380, 480)
    return murmur([(0, a, a * 1.9), (0.13, a * 1.8, a * 1.2), (0.27, a * 1.3, a * 0.7)], 1.2)


def cloth() -> Arr:
    return band(noise(0.16), 500, 3500) * np.sin(np.pi * np.linspace(0, 1, int(0.16 * SR))) ** 2 * 0.5


# --- the house and the Lodger ---------------------------------------------------------------------
def shift() -> Arr:
    """The house turning over in bed."""
    x = t(3.2)
    env = np.sin(np.pi * np.minimum(1, x / 3.2)) ** 0.8
    groan = drive(np.sin(sweep(58 + 14 * np.sin(2 * np.pi * 0.7 * x) + 5 * band(noise(3.2), 0, 9))), 2)
    creaks = mix(*[(rng.uniform(0.1, 2.5), modes(0.4, [f, f * 1.7, f * 2.6], [12, 17, 26], [0.3, 0.2, 0.15])) for f in rng.uniform(180, 700, 12)])
    low = band(noise(3.2), 25, 130) * 2.4
    return hall(mix((0, (groan * 0.35 + low) * env), (0, creaks)), 2.6, 0.45)


def warn() -> Arr:
    x = t(3.6)
    low = band(noise(3.6), 22, 90) * 3 * (x / 3.6) ** 1.5
    rattle = mix(*[(rng.uniform(0.6, 3.4), modes(0.12, [f, f * 1.6], [50, 70], [0.12, 0.08])) for f in rng.uniform(900, 3000, 40)])
    return hall(mix((0, low), (0, rattle)), 1.6, 0.35)


def snore() -> Arr:
    """In, and out. The largest nose in the county."""
    a = t(1.9)
    flap = np.maximum(0, np.sin(sweep(27 + 5 * np.sin(2 * np.pi * 0.5 * a)))) ** 3
    inward = band(noise(1.9) * flap, 90, 900) * np.sin(np.pi * a / 1.9) ** 1.3 * 3.4
    b = t(1.7)
    whistle = np.sin(sweep(610 + 70 * np.sin(2 * np.pi * 1.1 * b))) * 0.05
    outward = (band(noise(1.7), 250, 1500) * 0.5 + whistle) * np.sin(np.pi * b / 1.7) ** 1.6
    return hall(mix((0, inward), (2.2, outward)), 2.0, 0.4)


def lodger_step() -> Arr:
    f = rng.uniform(62, 76)
    return hall(np.sin(sweep(np.linspace(f * 1.5, f, int(0.4 * SR)))) * decay(0.4, 11) + modes(0.4, [420, 690], [40, 55], [0.12, 0.1]) + band(noise(0.4), 80, 600) * decay(0.4, 22), 1.6, 0.4)


def lodger_hear() -> Arr:
    """A lamp clicked on, and an interested noise."""
    x = t(1.2)
    f = 92 + 46 * np.minimum(1, x / 0.8) ** 2
    hum = sum(np.sin(sweep(f * k)) / k for k in range(1, 7))
    voice = (band(hum, 180, 420) + 0.35 * band(hum, 700, 1100)) * np.sin(np.pi * x / 1.2) ** 0.7
    return hall(mix((0, tick() * 1.6), (0.12, voice)), 1.8, 0.45)


def lodger_wake() -> Arr:
    x = t(2.8)
    rise = drive(np.sin(sweep(52 + 9 * x)) + 0.5 * np.sin(sweep((52 + 9 * x) * 1.06)), 3) * (x / 2.8) ** 2 * 0.5
    chain = [(0.3, tick() * 2), (0.55, tick() * 2.4), (2.55, bump_metal()[:, 0] * 0.5)]
    return hall(mix((0, rise), *chain), 2.6, 0.5)


def hunt() -> Arr:
    """He has seen you."""
    x = t(1.7)
    strings = sum(np.sign(np.sin(sweep(hz(n) * (1 + 0.012 * np.sin(2 * np.pi * (6 + i) * x))))) for i, n in enumerate((62, 63, 68, 69, 75)))
    stab = band(strings, 300, 3800) * decay(1.7, 2.2, 0.008) * 0.16
    return hall(mix((0, stab), (0, bump_heavy()[:, 0] * 1.1)), 2.2, 0.5)


def catch() -> Arr:
    chomps = [(0.15 + i * 0.23, mix((0, band(noise(0.12), 300, 2600) * decay(0.12, 40) * 1.5), (0.02, modes(0.2, [230, 520], [30, 44], [0.5, 0.3])))) for i in range(8)]
    x = t(2.4)
    growl = band(drive(np.sin(sweep(70 + 12 * np.sin(2 * np.pi * 9 * x))), 4), 90, 700) * np.sin(np.pi * x / 2.4) * 0.5
    return hall(mix((0, growl), *chomps), 1.2, 0.35)


def stun() -> Arr:
    rings = [(i * 0.12, tine(hz(91 - i * 2 + (i % 2) * 5), 0.7) * 0.6) for i in range(9)]
    return hall(mix((0, bump_metal()), *rings), 1.2, 0.35, 8000)


def tidy() -> Arr:
    return hall(murmur([(0, 105, 130), (0.2, 130, 100), (0.42, 100, 90)], 0.6), 1.6, 0.4)


def thud() -> Arr:
    return hall(mix((0, bump_heavy()[:, 0]), (0, band(noise(0.5), 200, 2500) * decay(0.5, 14) * 0.9)), 1.0, 0.3)


def tear() -> Arr:
    x = t(0.7)
    rip = band(noise(0.7), 900, 7000) * (0.4 + 0.6 * (np.sin(sweep(40 + 120 * x)) > 0)) * np.minimum(1, (0.7 - x) * 8)
    return mix((0, rip * 0.7), (0.5, pop()[:, 0] * 0.6))


def terror() -> Arr:
    x = t(3.4)
    f = 180 * 2 ** (np.minimum(x, 2.6) * 0.75)
    scream = sum(np.sin(sweep(f * k * (1 + 0.01 * np.sin(2 * np.pi * 6.5 * x)))) / k for k in (1, 1.5, 2.02, 3.1))
    return hall(band(drive(scream, 3), 200, 3600) * (x / 3.4) ** 0.6 * np.minimum(1, (3.4 - x) * 5) * 0.55 + band(noise(3.4), 30, 200) * 1.6, 3.0, 0.55)


def click() -> Arr:
    return mix((0, tick() * 0.8), (0.01, cloth() * 0.5))


def hover() -> Arr:
    return tine(hz(88), 0.35) * 0.35


# --- loops ----------------------------------------------------------------------------------------
def fold(x: Arr, s: float) -> Arr:
    """Makes x loop after s seconds by laying what rings on over the start."""
    n = int(s * SR)
    if x.ndim == 1:
        x = np.repeat(x[:, None], 2, 1)
    out = x[:n].copy()
    rest = x[n:]
    while len(rest):
        m = min(n, len(rest))
        out[:m] += rest[:m]
        rest = rest[m:]
    return out


def texture(s: float, lo: float, hi: float) -> Arr:
    """Noise with no seam: made from whole waves of the loop's own length."""
    n = int(s * SR)
    out = []
    for _ in range(2):
        spec = np.fft.rfft(rng.normal(size=n))
        f = np.fft.rfftfreq(n, 1 / SR)
        spec *= np.exp(-0.5 * (np.log(np.maximum(f, 1) / np.sqrt(lo * hi)) / (np.log(hi / lo) / 2.4)) ** 2)
        x = np.fft.irfft(spec, n)
        out.append(x / x.std() * 0.2)
    return np.column_stack(out)


def whole(f: float, s: float) -> float:
    return round(f * s) / s


def loop_vacuum() -> tuple[Arr, float]:
    s = 2.0
    x = t(s)
    motor = sum(np.sin(2 * np.pi * whole(f, s) * x + 0.5 * np.sin(2 * np.pi * 3 * x)) * g for f, g in ((118, 0.5), (236, 0.35), (471, 0.2), (948, 0.12)))
    return texture(s, 500, 4500) * 1.4 + drive(motor, 1.5)[:, None] * 0.35, s


def loop_lamp() -> tuple[Arr, float]:
    """Mains hum and moths: how you know he is near."""
    s = 4.0
    x = t(s)
    hum = sum(np.sin(2 * np.pi * f * x) * g for f, g in ((50, 0.5), (100, 0.6), (150, 0.25), (200, 0.3), (400, 0.14), (600, 0.08)))
    hum *= 1 + 0.25 * np.sin(2 * np.pi * 0.5 * x)
    moths = texture(s, 1800, 5000) * (np.maximum(0, np.sin(2 * np.pi * 21 * x)) * np.maximum(0, np.sin(2 * np.pi * 0.75 * x)))[:, None]
    return hum[:, None] * 0.4 + moths, s


def loop_water() -> tuple[Arr, float]:
    s = 6.0
    drops = mix(*[(rng.uniform(0, s), np.sin(sweep(np.linspace(f, f * 1.7, int(0.06 * SR)))) * decay(0.06, 50) * 0.35) for f in rng.uniform(500, 1700, 22)])
    return fold(hall(drops, 2.4, 0.6, 6000), s) + texture(s, 200, 900) * 0.25, s


def loop_night() -> tuple[Arr, float]:
    s = 12.0
    x = t(s)
    wind = texture(s, 160, 700) * (0.6 + 0.4 * np.sin(2 * np.pi * x / s))[:, None]
    crickets = np.sin(2 * np.pi * 4300 * x) * (np.sin(2 * np.pi * 26 * x) > 0.2) * (np.sin(2 * np.pi * 0.75 * x) > 0.3) * 0.02
    return wind + crickets[:, None], s


def loop_heart() -> tuple[Arr, float]:
    s = 0.8
    beat = np.sin(sweep(np.linspace(78, 44, int(0.2 * SR)))) * decay(0.2, 18, 0.004)
    return fold(mix((0.02, beat), (0.24, beat * 0.7), (s, np.zeros(10))), s), s


BPM = 76
BEAT = 60 / BPM
# A lullaby in D minor that never quite gets home: (beat, note, length in beats)
TUNE = [
    (0, 74, 2), (2, 77, 1), (3, 76, 2), (5, 72, 1), (6, 74, 3), (9, 69, 3),
    (12, 70, 2), (14, 74, 1), (15, 72, 2), (17, 69, 1), (18, 67, 3), (21, 69, 3),
    (24, 74, 2), (26, 77, 1), (27, 81, 2), (29, 79, 1), (30, 77, 3), (33, 76, 3),
    (36, 74, 1), (37, 73, 1), (38, 74, 1), (39, 76, 2), (41, 73, 1), (42, 74, 5),
]
CHORDS = [(0, (50, 57, 65)), (6, (46, 53, 62)), (12, (43, 50, 58)), (18, (48, 55, 64)), (24, (50, 57, 65)), (30, (46, 53, 62)), (36, (45, 52, 61)), (42, (50, 57, 65))]
SONG = 48 * BEAT


def lullaby(detune: float, thin: bool) -> list[tuple[float, Arr]]:
    parts = []
    for i, (beat, note, _) in enumerate(TUNE):
        if thin and i % 3 == 1:
            continue
        wind = 1 + 0.0035 * np.sin(beat * 0.7)  # the spring runs unevenly
        parts.append((max(0, beat * BEAT + rng.normal(0, 0.012)), tine(hz(note + detune) * wind, 2.6) * rng.uniform(0.75, 1)))
    return parts


def pad_chord(notes: tuple[int, ...], s: float, bright: float) -> Arr:
    x = t(s)
    env = np.minimum(1, x / 1.6) * np.minimum(1, (s - x) / 1.4)
    out = np.zeros((len(x), 2))
    for n in notes:
        for ear in range(2):
            f = hz(n) * (1 + rng.uniform(-0.003, 0.003))
            wave = sum(np.sin(2 * np.pi * f * k * x + rng.uniform(0, 6)) / k**1.7 for k in range(1, 7))
            out[:, ear] += wave * env * 0.10
    return band(out, 60, 500 + 1800 * bright)


def music_menu() -> tuple[Arr, float]:
    parts = lullaby(0, False)
    for beat, chord in CHORDS:
        for k, n in enumerate(chord):
            for bar in (0, 3):
                parts.append(((beat + bar + k) * BEAT, pluck(hz(n + 12), 2.2, 0.25) * 0.30))
        parts.append((beat * BEAT, pad_chord(chord, 6 * BEAT + 1.4, 0.3) * 0.8))
    return fold(hall(mix(*parts), 3.0, 0.5, 6000), SONG), SONG


def music_calm() -> tuple[Arr, float]:
    """The same tune, half remembered."""
    parts = [(a, p * 0.55) for a, p in lullaby(-12, True)]
    parts += [(beat * BEAT, pad_chord(chord, 6 * BEAT + 1.4, 0.15) * 1.25) for beat, chord in CHORDS]
    return fold(hall(mix(*parts), 4.0, 0.7, 3200), SONG), SONG


def music_tense() -> tuple[Arr, float]:
    """Laid over the calm as he stirs: low strings, a wrong note, something ticking."""
    parts = []
    for beat, chord in CHORDS:
        s = 6 * BEAT + 1.2
        x = t(s)
        env = np.minimum(1, x / 2) * np.minimum(1, (s - x) / 1.2)
        for n in (chord[0] - 12, chord[0] - 11.6, chord[2] + 1):
            f = hz(n) * (1 + 0.004 * np.sin(2 * np.pi * 5.1 * x))
            parts.append((beat * BEAT, band(sum(np.sin(sweep(f * k)) / k for k in range(1, 10)), 60, 1300) * env * 0.12))
    for i in range(96):
        parts.append((i * BEAT / 2, tick() * (0.35 if i % 4 == 0 else 0.16)))
    return fold(hall(mix(*parts), 3.0, 0.45, 3000), SONG), SONG


def music_hunt() -> tuple[Arr, float]:
    """A waltz for someone with very long legs."""
    fast = 60 / 168
    parts = []
    for bar in range(16):
        at = bar * 3 * fast
        root = (38, 38, 39, 38, 41, 41, 39, 37)[bar % 8]
        parts.append((at, pluck(hz(root), 0.9, 0.8) * 1.3))
        parts.append((at, bump_heavy()[:, 0] * 0.45))
        for k in (1, 2):
            for n in (root + 24, root + 27, root + 30):
                parts.append((at + k * fast, pluck(hz(n), 0.3, 0.9) * 0.42))
            parts.append((at + k * fast, band(noise(0.08), 3000, 9000) * decay(0.08, 60) * 0.5))
        if bar % 2:
            for k, n in enumerate((root + 36, root + 39, root + 42, root + 37)):
                parts.append((at + (1 + k * 0.5) * fast, tine(hz(n), 0.6) * 0.45))
    s = 48 * fast
    return fold(hall(mix(*parts), 1.4, 0.3, 5000), s), s


def win() -> Arr:
    parts = [(i * 0.17, tine(hz(n), 2.4)) for i, n in enumerate((62, 66, 69, 74, 78, 81, 86))]
    parts += [(1.3, pluck(hz(n), 3, 0.5) * 0.5) for n in (50, 57, 62, 66, 69)]
    return hall(mix(*parts), 2.8, 0.45, 8000)


def lose() -> Arr:
    parts = [(i * 0.36, pluck(hz(n), 1.8, 0.5) * 0.8) for i, n in enumerate((65, 64, 63, 62))]
    x = t(1.8)
    parts.append((1.5, band(sum(np.sin(sweep(hz(38) * (1 + 0.02 * np.sin(2 * np.pi * 6 * x)) * k)) / k for k in range(1, 8)), 60, 1200) * decay(1.8, 1.6, 0.05) * 0.6))
    return hall(mix(*parts), 2.0, 0.4)


ONE = {f.__name__: f for f in (splash, crack, pack, quota, bell, alarm, tick, phone, zap_shrink, zap_grow, inflate, pop, gulp, spit, grumble, sorry, shift, warn, snore, lodger_hear, lodger_wake, hunt, catch, stun, tidy, thud, tear, terror, click, hover, win, lose, cloth)}
MANY = {f.__name__: f for f in (step_wood, step_soft, step_wet, step_gum, honk, bump_wood, bump_heavy, bump_glass, bump_metal, bump_piano, bump_spring, bump_soft, lodger_step, hoy, yelp)}
LOOPS = {f.__name__: f for f in (loop_vacuum, loop_lamp, loop_water, loop_night, loop_heart, music_menu, music_calm, music_tense, music_hunt)}


def make(name: str) -> tuple[str, float]:
    """Renders one file; returns its name and, for loops, its length."""
    global rng
    rng = np.random.default_rng(list(name.encode()))
    length = 0.0
    if name in LOOPS:
        x, length = LOOPS[name]()
        pad = int(PAD * SR)
        x = np.vstack([x[-pad:], x, x[:pad]])
    else:
        base: Callable[[], Arr] = ONE.get(name) or MANY[name.rsplit("_", 1)[0]]
        x = base()
        n = min(len(x), 200)
        x[-n:] *= (np.linspace(1, 0, n)[:, None] if x.ndim == 2 else np.linspace(1, 0, n))
    x = x / np.abs(x).max() * 0.89
    stereo = x.ndim == 2
    rate = "144k" if name.startswith("music") else "96k" if stereo else "64k"
    subprocess.run(
        ["ffmpeg", "-loglevel", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "2" if stereo else "1", "-i", "-", "-c:a", "aac", "-b:a", rate, str(OUT / f"{name}.m4a")],
        input=x.astype("<f4").tobytes(), check=True,
    )
    return name, length


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    every = [*LOOPS, *ONE, *(f"{n}_{i}" for n in MANY for i in range(3))]
    names = sys.argv[1:] or every
    index_path = ROOT / "src" / "audio" / "index.json"
    index = json.loads(index_path.read_text()) if index_path.exists() else {}
    with ProcessPoolExecutor(max(1, (os.cpu_count() or 2) // 2)) as pool:
        for name, length in pool.map(make, names):
            index[name] = round(length, 5)
    index = {n: index[n] for n in sorted(index) if n in every}
    index_path.write_text(json.dumps(index, indent=2) + "\n", newline="\n")
    print(len(names), "sounds,", sum(f.stat().st_size for f in OUT.glob("*.m4a")) // 1024, "KB")


if __name__ == "__main__":
    main()
