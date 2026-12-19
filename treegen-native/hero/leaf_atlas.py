"""Build the summer English Oak's four leaf materials from the same vascular skeleton.

Run with Python and NumPy, passing the destination texture directory.
Each tile covers a 72 × 100 mm card, viewed from above, tip towards +V.
Construction coordinates below are tenths of a millimetre, measured from
the centre of the base edge. The atlas uses straight alpha and RGB bleed.
"""
from pathlib import Path
import math
import struct
import sys
import zlib

import numpy as np


def write_png(path, pixels):
    """8-bit, no gamma conversion. Leave the working colour space to the material."""
    h, w, channels = pixels.shape
    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))

    rows = np.empty((h, 1 + w * channels), np.uint8)
    rows[:, 0] = 1  # PNG Sub
    rows[:, 1:] = pixels.reshape(h, -1)
    rows[:, 1 + channels:] -= rows[:, 1:-channels]
    header = struct.pack(">2I5B", w, h, 8, {1: 0, 3: 2, 4: 6}[channels], 0, 0, 0)
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
                     + chunk(b"IDAT", zlib.compress(rows.tobytes(), 4)) + chunk(b"IEND", b""))


# Lobe apex (x, y), origin of its vein on the midrib, next sinus (x, y).
# Left and right flushes are intentionally staggered. The recurved first
# lobes flank the short petiole. Each terminal lobe grows from both sides.
BLADES = [
    (((124, 127, 134, 108, 188), (202, 237, 178, 133, 289),
      (227, 435, 262, 162, 455), (278, 648, 407, 129, 609),
      (203, 816, 567, 98, 819)),
     ((111, 135, 139, 95, 180), (186, 262, 191, 139, 323),
      (251, 469, 307, 154, 473), (265, 661, 452, 188, 670),
      (181, 833, 604, 84, 778))),
    (((102, 121, 132, 95, 164), (163, 232, 169, 123, 260),
      (227, 377, 240, 150, 390), (247, 554, 356, 192, 558),
      (193, 724, 496, 128, 704), (156, 853, 666, 86, 854)),
     ((113, 119, 128, 90, 167), (176, 241, 178, 117, 286),
      (215, 404, 264, 165, 421), (251, 577, 383, 135, 559),
      (218, 752, 534, 130, 747), (152, 852, 698, 67, 824))),
    (((136, 121, 132, 121, 208), (241, 315, 193, 138, 327),
      (284, 510, 308, 202, 532), (304, 697, 457, 185, 697),
      (212, 850, 615, 85, 811)),
     ((128, 134, 142, 129, 210), (211, 342, 211, 156, 346),
      (292, 567, 353, 169, 566), (269, 743, 504, 125, 695),
      (215, 864, 665, 112, 859))),
    (((101, 122, 136, 112, 202), (190, 317, 200, 122, 314),
      (271, 486, 319, 210, 482), (287, 610, 425, 163, 593),
      (242, 742, 520, 155, 727), (161, 859, 652, 85, 817)),
     ((111, 129, 134, 108, 188), (183, 273, 182, 114, 280),
      (244, 443, 280, 129, 402), (286, 645, 396, 209, 658),
      (210, 814, 573, 102, 757))),
]


def smooth(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2*x)


def blend(a, b, t):
    return a + (b - a)*t


def noise(rng, x, y, scale):
    """Smooth signed value noise, in physical leaf coordinates."""
    data = rng.standard_normal((int(1150/scale)+3, int(900/scale)+3), dtype=np.float32)
    u, v = (x+450)/scale, (y+75)/scale
    i, j = u.astype(np.int32), v.astype(np.int32)
    a = smooth(u - i.astype(np.float32))
    b = smooth(v - j.astype(np.float32))
    return blend(blend(data[j, i], data[j, i+1], a), blend(data[j+1, i], data[j+1, i+1], a), b)


def areoles(rng, x, y, scale):
    """Fine veinlets enclosing islands of lamina. Return strength at cell walls."""
    u, v = (x+450)/scale, (y+75)/scale
    i, j = u.astype(np.int32), v.astype(np.int32)
    p, q = rng.uniform(.07, .93, (2, int(1150/scale)+4, int(900/scale)+4)).astype(np.float32)
    first = second = np.full(x.shape, 1e6, np.float32)
    for du in (-1, 0, 1):
        for dv in (-1, 0, 1):
            a, b = i + du, j + dv
            d = ((u - a.astype(np.float32) - p[b, a])**2
                 + (v - b.astype(np.float32) - q[b, a])**2)
            second = np.minimum(second, np.maximum(first, d))
            first = np.minimum(first, d)
    return np.exp(-((np.sqrt(second) - np.sqrt(first)) * scale / 1.1)**2)


def outline(lobes):
    """Trace one edge, matching tangents as the margin turns into each bay."""
    prev = np.array([0., 94.])
    tangent = np.array([.7, -.65])
    points = [prev]
    def arc(end, direction, out_len, in_len):
        nonlocal prev, tangent
        a = prev + tangent * out_len
        b = end - direction * in_len
        for t in np.arange(1, 19) / 18:
            s = 1-t
            points.append(s**3 * prev + 3*s*s*t * a + 3*t*t*s * b + t**3 * end)
        prev, tangent = end, direction

    for k, (x, y, source, u, v) in enumerate(lobes):
        axis = math.atan2(y-source, x)
        normal = np.array([-math.sin(axis), math.cos(axis)])
        scale = min(1.08, .86 + .22 * (y/720)) * (5/len(lobes))**.55
        if not k:
            arc(np.array([x, y]), normal, 40, 69)
        else:
            arc(np.array([x, y]), normal, 32*scale, 92*scale)
        angle = (axis + (math.atan2(lobes[k+1][1]-lobes[k+1][2], lobes[k+1][0])
                         if k+1 < len(lobes) else math.pi/2)) * .5
        notch = np.array([-math.sin(angle), math.cos(angle)])
        arc(np.array([u, v]), notch, 43 if not k else 94*scale, 22 if not k else 29*scale)
    arc(np.array([0., 965.]), np.array([-1., 0.]), 42, 134)
    return np.array(points)


def stroke(field, line, pad, contour=False):
    """Rasterise a narrow distance band along a polyline in template space."""
    n = len(field)
    dx, dy = 720/n, 1000/n
    for (x0, y0), (x1, y1) in zip(line, line[1:]):
        l, r = max(0, int((min(x0, x1)+360-pad)/dx)), min(n, int((max(x0, x1)+360+pad)/dx)+1)
        b, t = max(0, int((min(y0, y1)-pad)/dy)), min(n, int((max(y0, y1)+pad)/dy)+1)
        x = (np.arange(l, r)+.5)*dx - 360 - x0
        y = (np.arange(b, t)[:, None]+.5)*dy - y0
        hx, hy = x1-x0, y1-y0
        f = np.clip((x*hx+y*hy)/(hx*hx+hy*hy+1e-12), 0, 1)
        a = field[b:t, l:r]
        dist = np.hypot(x-f*hx, y-f*hy)
        if contour:
            a[:] = np.copysign(np.minimum(np.abs(a), dist), a)
            # Even/odd crossing rule handles lobes that fold over their neighbours.
            if hy:
                for row in range(math.ceil(min(y0,y1)/dy-.5), math.ceil(max(y0,y1)/dy-.5)):
                    cross = x0 + hx*((row+.5)*dy-y0)/hy
                    field[row, :math.ceil((cross+360)/dx-.5)] *= -1
        else:
            np.minimum(a, dist, out=a)


def sample(field, x, y):
    n = len(field)
    u = np.clip((x+360)*(n/720)-.5, 0, n-1.01)
    v = np.clip(y*(n/1000)-.5, 0, n-1.01)
    i, j = u.astype(np.int32), v.astype(np.int32)
    a, b = u - i.astype(np.float32), v - j.astype(np.float32)
    return blend(blend(field[j, i], field[j, i+1], a),
                 blend(field[j+1, i], field[j+1, i+1], a), b)


def venation(rng, variant, x, y):
    """One primary rib per lobe, connected by a ladder of smaller arcuate veins."""
    margin = np.full(x.shape, -20, np.float32)
    ribs = np.full(x.shape, 50, np.float32)
    bridges = np.full(x.shape, 6, np.float32)
    for sign, lobes in zip((-1, 1), BLADES[variant]):
        stroke(margin, outline(lobes)*[sign, 1], 20, True)
        ts = np.linspace(0, 1, 33)[:, None]
        curves = []
        for u, v, stem, _, _ in (*lobes, (0, 965, 800, 0, 0)):
            root, end = np.array([0, stem]), np.array([sign*u, v])
            bend = rng.uniform(-.16, .07)
            bow = bend * np.array([sign*(v-stem), -u])
            curve = blend(root, end, ts) + 4*ts*(1-ts)*bow
            if u:
                stroke(ribs, curve, 50)
            curves.append(curve)
        for low, high in zip(curves, curves[1:]):
            span = math.dist(low[0], low[-1])
            s = np.linspace(0, 1, 10)[:, None]
            for k in np.arange(.08, 1.2, 20/span):
                f = k + rng.uniform(-.017, .017)
                g = f + rng.uniform(-.12, .02)
                a = low[min(32, round(f*32))] + max(0, f-1)*(low[-1]-low[0])
                b = high[np.clip(round(g*32), 0, 32)] + max(0, g-1)*(high[-1]-high[0])
                bend = (low[-1]-low[0]) * rng.uniform(.015, .068)
                rib = blend(a, b, s) + 4*s*(1-s)*bend
                rib += rng.normal(size=rib.shape)*np.sin(s*np.pi)*1.6
                stroke(bridges, rib, 6)
    return sample(margin, x, y), sample(ribs, x, y), sample(bridges, x, y)


def blade(variant, n):
    rng = np.random.default_rng(90550+variant)
    x, y = np.meshgrid(((np.arange(n, dtype=np.float32)+.5)/n-.5)*720,
                       (np.arange(n, dtype=np.float32)+.5)/n*1000)
    def grain(scale):
        return noise(rng, x, y, scale)

    # Deflect the whole vascular system together, keeping the stem centred.
    phase = (1.1, 4.5, 2.9, 5.6)[variant]
    centre = (np.sin(.0063*y+phase)*18 + np.sin(.016*y+phase)*4
              + (14, -20, 26, -17)[variant]*(y/965)**2) * smooth((y-38)/280)
    warp = smooth((y-45)/100)
    u = x - centre + warp*(grain(59)*4.2 + grain(21)*1.1 + grain(6)*.38)
    v = y + warp*(grain(70)*5.2 + grain(24)*1.2 + grain(6)*.45)
    edge, d, fine = venation(rng, variant, u, v)
    cells = areoles(rng, u + grain(7)*1.35, v + grain(7)*1.35, 9)
    cells += .52*areoles(rng, u, v, 4.3)
    width = .86 + 5.5 * np.clip(1-y/965, 0, 1)**1.4 + 2.6*smooth((130-y)/45)
    petiole = np.minimum(width-np.abs(u), y-35)
    petiole = np.minimum(petiole, 160-y)
    edge += grain(10)*1.15 + grain(3.3)*.54 + grain(1.2)*.28 + grain(29)*2.5
    margin = np.maximum(edge, petiole)
    # Occasional bites and a few tiny beetle holes. No holes through the stem.
    damage = ((), ((-233, 544, 11), (-225, 526, 6), (123, 327, 4)),
              ((204, 323, 14), (197, 304, 9), (182, 326, 6), (-169, 606, 4)),
              ((-237, 741, 17), (-207, 737, 9), (-210, 750, 8), (-172, 676, 5),
               (152, 551, 6), (145, 540, 3), (163, 557, 4)))[variant]
    bite = np.full_like(x, 60)
    for cx, cy, r in damage:
        bite = np.minimum(bite, np.hypot(u-cx, (v-cy)*1.15) - r)
    bite += .8*grain(4) + .43*grain(1.6)
    margin = np.minimum(margin, bite)
    alpha = smooth(margin*(n/1380)+.5)

    # Larger veins form gentle folds in the blade. The smaller ones divide
    # the surface into tiny convex islands that break up specular highlights.
    lateral = np.abs(u)
    main = np.exp(-(u/width)**2)
    reach = np.clip(1 - lateral/360 - y/2400, .04, 1)
    secondary = np.exp(-(d/(.57 + 1.42*reach))**2)
    ribs = np.maximum(main, secondary * (.52 + reach*.37))
    minor = np.exp(-(fine/.91)**2)
    fold = np.exp(-(d/19)**2)
    rim = np.exp(-(margin/1.7)**2)
    micro = grain(1.25)
    fleck = grain(3.8)
    bloom = grain(18)
    cloud = grain(68)
    relief = (width*.53*main + secondary*(.38+.36*reach) - 1.17*fold
              - .13*minor - .074*cells + .31*rim + .048*micro + .095*fleck
              + .48*bloom + 1.5*cloud - 1.6*np.exp(-(lateral/(4*width+8))**2))
    dy, dx = np.gradient(relief, 1000/n, 720/n)
    norm = np.stack([-dx, -dy, np.ones_like(dx)], axis=-1)
    norm /= np.linalg.norm(norm, axis=-1, keepdims=True)
    rough = .475 + .03*cloud + .033*bloom + .047*micro + .02*cells + .08*ribs

    # Broad changes in chlorophyll give way to pinpricks of wear at the edges.
    base = np.array(((71, 103, 39), (82, 113, 36), (62, 93, 37), (94, 118, 39))[variant], np.float32)
    tone = cloud*5 + bloom*3.6 + fleck*2.55 + micro*3.35 + cells*5 + minor*7
    warm = grain(28)*4.1 + grain(7)*2.8 + (y/1000-.5)*8
    pigment = base + tone[..., None] + warm[..., None]*np.array([1, .45, -.55], np.float32)
    gold = smooth((cloud*.54 + bloom*.54 + grain(9)*.51 + micro*.14 - 1.14)/1.16)
    pigment = blend(pigment, [172, 150, 39], gold[..., None]*.77)
    vein = np.maximum(ribs, .92*smooth((142-y)/18)*smooth((width+4-lateral)/5))
    pigment = blend(pigment, [166, 164, 71], (.92*vein)[..., None])
    pigment += (.35*tone + fold*3 + 18*rim + 6*np.exp(-np.maximum(edge, 0)/8))[..., None]
    rust = smooth((.68*fleck + .44*bloom + .32*micro - 1.65)/.51)
    rust = np.maximum(rust, smooth((3.2-bite + micro*.6)/3))
    pigment = blend(pigment, [108, 66, 26], rust[..., None]*.86)
    rough = np.clip(rough + rust*.15, .32, .78)

    def byte(values):
        return np.clip(values+.5, 0, 255).astype(np.uint8)

    return (byte(np.dstack([pigment, alpha*255])), byte((norm*.5+.5)*255),
            byte(rough[..., None]*255))


def main(folder, size=1024):
    folder.mkdir(parents=True, exist_ok=True)
    leaves = [blade(i, size) for i in range(4)]
    for name, tiles in zip(("basecolor", "normal", "roughness"), zip(*leaves)):
        stacked = np.vstack([np.hstack(tiles[:2]), np.hstack(tiles[2:])])
        write_png(folder / f"oak_leaf_{name}.png", stacked[::-1])


if __name__ == "__main__":
    main(Path(sys.argv[1]))
