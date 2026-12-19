"""Grow tileable English Oak bark maps. Requires Python 3 and NumPy.

python bark.py ./textures

One repeat is 1.4 m. Read height as 32 mm from black to white, neutral at
50%. Normal is in tangent space with the green channel pointing up the image.
"""
import argparse
from functools import lru_cache
from pathlib import Path
import struct
import zlib

import numpy as np


def png(path, pixels):
    """Write a non-interlaced grayscale or RGB PNG without an imaging package."""
    h, w = pixels.shape[:2]
    depth = pixels.dtype.itemsize * 8
    kind = 0 if pixels.ndim == 2 else 2
    if depth == 16:
        pixels = pixels.astype(">u2")
    data = pixels.reshape(h, -1).view(np.uint8)
    data = np.pad(data, ((0, 0), (1, 0)))

    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(data, zlib.crc32(tag)))

    with path.open("wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n")
        f.write(chunk(b"IHDR", struct.pack(">2I5B", w, h, depth, kind, 0, 0, 0)))
        f.write(chunk(b"IDAT", zlib.compress(data, level=2)))
        f.write(chunk(b"IEND", b""))


def clip(x):
    return np.clip(x, 0, 1)


def smooth(x):
    x = clip(x)
    return x * x * (3 - 2 * x)


def sample(array, u, v, soft=False):
    """Periodic sampling in image space, positive v going down."""
    rows, cols = array.shape
    x, y = u * cols - .5, v * rows - .5
    a, b = np.floor(x), np.floor(y)
    s, t = x - a, y - b
    if soft:
        s, t = smooth(s), smooth(t)
    i, j = a.astype("i") % cols, b.astype("i") % rows
    k, l = (i + 1) % cols, (j + 1) % rows
    return ((1 - t) * ((1 - s) * array[j, i] + s * array[j, k]) +
            t * ((1 - s) * array[l, i] + s * array[l, k]))


@lru_cache(maxsize=32)
def lattice(cols, rows, seed):
    rng = np.random.default_rng(seed)
    return rng.standard_normal((rows, cols), dtype="f")


def noise(u, v, cols, rows, seed):
    return sample(lattice(cols, rows, seed), u, v, True)


def cracks(n, columns, rows, seed):
    """Open tapering splits in the cambium, with lateral forks.

    Profiles have a deep narrow core and shoulders which lift on either side.
    The cracks wrap around both axes and stop when they merge with deeper ones.
    """
    rng = np.random.default_rng(seed)
    random = rng.uniform
    depth = np.zeros((n, n), "f")
    step, span = n / columns, n / rows

    def slit(x0, y0, length, width, strength, slope, fork):
        y = np.arange(int(y0), int(y0 + length))
        if len(y) < 2:
            return
        t = np.linspace(0, 1, len(y))
        u = np.sin(np.pi * t) ** random(.34, .97)
        bend = np.interp(t, np.linspace(0, 1, 7), rng.normal(0, .35, 7))
        x = x0 + slope * t + width * (random(-1, 1) * u + 1.22 * bend)
        r = width * (.28 + .72 * u) * np.interp(t, np.linspace(0, 1, 10), random(.54, 1.35, 10))
        a = strength * u * np.interp(t, np.linspace(0, 1, 6), random(.72, 1.22, 6))
        w = int(2 * width + 2)
        col = x.astype("i")[:, None] + np.arange(-w, w + 1)
        d = np.abs(col - x[:, None]) / r[:, None]
        profile = .38 * smooth(1 - d * 2.05) + .62 * smooth(1 - d * .68)
        profile -= .079 * smooth(1 - np.abs(d - 1.26) * 2.0)
        index = y[:, None] % n, col % n
        here = depth[index]
        cut = profile * a[:, None]
        depth[index] = np.where((cut < 0) & (here <= 0), np.minimum(here, cut), np.maximum(here, cut))
        if not fork:
            return
        for _ in range(rng.integers(1, 4)):
            start = rng.integers(len(t) // 6, len(t) * 5 // 6)
            delta = step * random(.13, .62) * rng.choice([-1, 1])
            slit(x[start], y[start], length * random(.19, .66), width * random(.22, .67),
                 strength * random(.39, .88), delta, False)

    for j in range(rows):
        offset = random(0, 1)
        for i in range(columns):
            x = step * (i + offset + random(-.36, .36))
            y = span * (j + random(-.45, .45))
            slit(x, y, span * random(.53, 1.74), step * random(.071, .29), random(.59, 1.26),
                 step * random(-.69, .69), random() < .74)
    return depth


def bark(u, v, fractures):
    # Bend with trunk growth. Successive smaller displacements tear the edges.
    s = u + .006 * noise(u, v, 6, 5, 1) + .0026 * noise(u, v, 19, 14, 2)
    t = v + .009 * noise(u, v, 10, 6, 3)
    s = s + .00122 * noise(s, t, 39, 32, 4) + .00057 * noise(s, t, 107, 89, 5)
    t = t + .0027 * noise(s, t, 49, 29, 6) + .0011 * noise(s, t, 159, 99, 7)
    salt = noise(u, v, 1531, 1292, 8)
    dust = noise(u, v, 3440, 3520, 9)
    grit = noise(u, v, 657, 542, 10)
    s = s + .00033 * noise(s, t, 291, 273, 11) + .00018 * grit + .00009 * salt
    t = t + .00041 * noise(s, t, 412, 211, 12) + .00016 * salt

    torn = noise(s, t, 173, 113, 27)
    flake = smooth((torn + .33 * grit + .18 * salt - .24) * 4.)
    s += .00095 * flake
    t += .0018 * flake
    wood = sample(fractures[0], s, t)
    splits = sample(fractures[1], s, t)
    fibres = sample(fractures[2], s, t)
    checks = sample(fractures[3], t, s)
    ring = noise(s, t, 26, 7, 13)
    chisel = noise(s, t, 85, 22, 14)
    grain = noise(s, t, 234, 41, 15)
    thread = noise(s, t, 732, 130, 16)
    fleck = noise(s, t, 247, 199, 17)
    chips = noise(s, t, 103, 95, 18)
    rip = smooth((.19 - np.abs(thread + .21 * grain)) * 5.5) * smooth(grain + .5)
    weather = noise(u, v, 11, 9, 19)
    age = noise(s, t, 32, 27, 20)
    rot = smooth(.48 + .49 * weather + .29 * age + .19 * chips + .14 * fleck)
    pores = smooth((grit + .68 * salt - 1.42) * 1.96)
    broken = smooth((np.abs(grain) + .41 * fleck + .22 * grit - 1.32) * 2)
    seams = .41 * splits + .16 * fibres + .27 * checks
    fracture = wood + seams * clip(1 - .65 * wood)
    cavity = clip(1.29 * fracture + .18 * broken + .10 * rip)

    # Patchy, crustose lichen. The margins are paler than the interior.
    colonies = noise(u, v, 37, 35, 21) + .51 * noise(u, v, 101, 121, 22)
    colonies += .38 * fleck + .31 * grit + .27 * salt + .32 * age - 1.27 * cavity
    crust = smooth((colonies - 1.48) * 4.9)
    rim = crust * smooth((1.93 - colonies) * 5.1)
    clean = smooth(.1 + .36 * age + .54 * rot + .13 * chips + .11 * salt)

    # Relief in millimetres, before normalization to the 32 mm range.
    h = (3.8 + 1.72 * ring + 1.01 * chisel + .46 * grain + .20 * thread +
         .65 * chips + .31 * fleck + .16 * grit + .069 * salt + .047 * dust)
    h += -.28 * rip - .49 * pores - .65 * broken + .45 * crust + .16 * rim + .75 * flake
    h -= 16.3 * fracture * (1 + .097 * chips)
    h = np.maximum(-16., h)

    value = (91 + 5 * ring + 5.2 * chisel + 3.6 * grain + 5.1 * thread +
             4 * chips + 4.5 * fleck + 5 * grit + 6.6 * salt + 6.8 * dust)
    value += 20 * clean - 57 * cavity - 16 * pores - 6 * rip - 7 * broken + 10 * flake
    russet = smooth(.32 + .42 * age + .22 * grain - .17 * weather)
    red = value + 7 + 8 * russet - 5 * rot
    green = value - 1 - 2 * russet + 3 * rot
    blue = value - 10 - 9 * russet - 2 * rot
    grey = 142 + 15 * grit + 11 * salt + 12 * dust + 22 * rim + 13 * age
    lichen = (.83 - .3 * rot) * crust
    rgb = np.stack([(1 - lichen) * channel + lichen * (grey + tint)
                    for channel, tint in zip((red, green, blue), (0, 6, -13))], axis=2)
    roughness = .74 + .07 * rot + .13 * cavity + .028 * grain + .043 * grit + .046 * dust + .07 * lichen
    return rgb, roughness, h


def bytes8(a):
    return np.clip(a + .5, 0, 255).astype(np.uint8)


def normals(height):
    # Image rows run opposite to the tangent-space bitangent.
    scale = len(height) / 2800
    dx = (np.roll(height, 1, axis=1) - np.roll(height, -1, axis=1)) * scale
    dy = (np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)) * scale
    inv = 1 / np.sqrt(1 + dx**2 + dy**2)
    return np.stack((dx * inv, dy * inv, inv), axis=2)


def generate(out, size):
    out.mkdir(parents=True, exist_ok=True)
    print("Splitting bark", flush=True)
    fractures = [cracks(size, cols, rows, seed)
                 for cols, rows, seed in [(29, 6, 23), (64, 18, 24), (159, 45, 25), (117, 44, 26)]]
    rgb = np.empty((size, size, 3), "u1")
    rough = np.empty((size, size), "u1")
    height = np.empty((size, size), "f")
    uv = (np.arange(size, dtype="f") + .5) / size
    for y in range(0, size, 128):
        row = slice(y, y + 128)
        color, roughness, h = bark(uv[None, :], uv[row, None], fractures)
        rgb[row], rough[row], height[row] = bytes8(color), bytes8(roughness * 255), h
        print(f"Rows {y + len(h)} / {size}", flush=True)
    del fractures
    lattice.cache_clear()
    print("Encoding maps", flush=True)
    png(out / "oak_bark_basecolor.png", rgb)
    png(out / "oak_bark_roughness.png", rough)
    png(out / "oak_bark_height.png", (clip(.5 + height / 32) * 65535 + .5).astype(">u2"))
    png(out / "oak_bark_normal.png", bytes8(127.5 * (1 + normals(height))))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--size", type=int, default=4096)
    args = parser.parse_args()
    generate(args.directory, args.size)
