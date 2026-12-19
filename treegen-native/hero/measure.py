"""Measure the final Y-up oak meshes and atlas. Run after make_oak.py.

From treegen-native use Blender's Python with hero/measure.py ../Oak.
"""
import argparse
import json
from pathlib import Path

import numpy as np
import OpenImageIO as oiio

from leaf_atlas import BLADES, outline


def stats(values):
    return {k: round(float(f(values)), 3) for k, f in
            [('min', np.min), ('mean', np.mean), ('max', np.max)]}


def norm(v):
    return np.linalg.norm(v, axis=-1)


def dbh(p, f):
    """Slice the bole at 1.3 m and integrate oriented segments by the shoelace rule."""
    above = (p[:, 1] >= 1.3)[f]
    tri = p[f[above.any(1) & ~above.all(1)]].astype(float)
    next_vert = np.roll(tri, -1, axis=1)

    def crossings(up):
        mask = ((tri[:, :, 1] >= 1.3) != up) & ((next_vert[:, :, 1] >= 1.3) == up)
        a, b = tri[mask], next_vert[mask]
        return a + (b-a) * ((1.3-a[:, 1])/(b[:, 1]-a[:, 1]))[:, None]

    a, b = crossings(True), crossings(False)
    area = .5 * abs(np.sum(a[:, 0]*b[:, 2]-a[:, 2]*b[:, 0]))
    return round(float(2*np.sqrt(area/np.pi)), 4)


def limbs(p, f):
    # Each limb starts a new strip of quads. Exclude the duplicate seam vertex.
    # Read just the first triangle of each side quad. Independent cap fans
    # follow the strips in the detailed build and must not count as limbs.
    f = f[(f[:,1] == f[:,0]+1) & (f[:,2] > f[:,0]+2)]
    bounds = np.r_[True, f[1:].min(1) > np.maximum.accumulate(f[:-1].max(1))]
    centres = [p[i:j-2].mean(0) for i, _, j in f[bounds]]
    return dict(scaffold_limbs=len(centres), first_limb_centre_height_m=round(float(np.min(centres, 0)[1]), 4))


def surface_area_mm2(grid, coords, mask):
    """Sum one side of the curved triangles weighted by opaque texel coverage."""
    # Each stem-to-tip row has two quads split bottom-left to top-right.
    n = mask.shape[0]
    y, x = np.nonzero(mask)
    u = ((x+.5)/n-coords[0,0,0])/(coords[0,1,0]-coords[0,0,0])
    v = ((y+.5)/n-coords[0,0,1])/(coords[1,0,1]-coords[0,0,1])
    inside = (u >= 0) & (u < 2) & (v >= 0) & (v < 4)
    u, v = u[inside], v[inside]
    tri = 2*(2*v.astype(int)+u.astype(int)) + ((v % 1) > (u % 1))
    pixels = np.bincount(tri, minlength=16).reshape(4,2,2)
    pixels_per_triangle = .5*n*n*(coords[0,1,0]-coords[0,0,0])*(coords[1,0,1]-coords[0,0,1])
    a = grid[:,:-1,:-1]
    diagonal = grid[:,1:,1:]-a
    area_a = norm(np.cross(grid[:,:-1,1:]-a, diagonal))*.5
    area_b = norm(np.cross(diagonal, grid[:,1:,:-1]-a))*.5
    return ((area_a*pixels[:,:,0]+area_b*pixels[:,:,1])/pixels_per_triangle).sum((1,2))


def foliage(p, uv, path):
    src = oiio.ImageInput.open(str(path))
    if not src:
        raise OSError(str(path))
    alpha = src.read_image(0, 0, 3, 4, oiio.UINT8)[::-1, :, 0] >= 128
    src.close()
    n = alpha.shape[0]//2
    grid = p.reshape(-1, 5, 3, 3)*1000.
    cards = uv.reshape(-1, 5, 3, 2)*2
    tiles = cards[:, 0, 0].astype(int)
    sizes, lobes = [], []
    for k, blade in enumerate(BLADES):
        x, y = k % 2, k//2
        mask = alpha[y*n:y*n+n, x*n:x*n+n]
        rows = np.flatnonzero(mask.any(1))
        # The ears extend below the point where the midrib joins the lamina.
        junction = outline(blade[0])[0, 1]/1000.
        idx = np.flatnonzero((tiles == [x, y]).all(1))
        g, coords = grid[idx], cards[idx[0]]-[x, y]
        segments = norm(np.diff(g[:, :, 1], axis=1))
        v = coords[:, 1, 1]

        def arc(t):
            fraction = np.clip((t-v[:-1])/np.diff(v), 0, 1)
            return (segments*fraction).sum(1)

        base, start, tip = arc(rows[0]/n), arc(junction), arc((rows[-1]+1)/n)
        # Unfold both sides along the atlas row with the greatest visible span.
        left = np.argmax(mask, 1)
        right = n-np.argmax(mask[:, ::-1], 1)
        row = rows[np.argmax((right-left)[rows])]
        t = np.interp((row+.5)/n, v, np.arange(len(v)))
        i = int(t)
        cross = g[:, i]+(t-i)*(g[:, i+1]-g[:, i])
        fractions = np.array([.5-left[row]/n, right[row]/n-.5])/np.diff(coords[0, :, 0])
        width = (norm(np.diff(cross, axis=1))*fractions).sum(1)
        area = surface_area_mm2(g, coords, mask)
        sizes.append(np.stack([tip-start, start-base, width, area], axis=1))
        lobes.extend(map(len, blade))
    length, petiole, width, area = np.concatenate(sizes).T
    return dict(count=len(grid), lamina_midrib_mm=stats(length), petiole_mm=stats(petiole),
                one_sided_area_cm2=stats(area/100), total_one_sided_m2=round(float(area.sum()/1e6), 2),
                width_at_widest_atlas_row_mm=stats(width), lobes_per_side=[min(lobes), max(lobes)])


def acorns(p, uv):
    """Read closed shells in generation order. Each ends with two centre caps."""
    ends = np.flatnonzero(uv[:, 1] == 1)+1
    fruits, clusters, stalks = [], [], []
    for i, j in zip(np.r_[0, ends[:-1]], ends):
        cols = np.flatnonzero(uv[i:j-2, 0] == 1)[0]+1
        rings = p[i:j-2].astype(float).reshape(-1, cols, 3)[:, :-1]*1000
        centres = rings.mean(1)
        if cols in (8, 15):
            stalks.append(norm(np.diff(centres, axis=0)).sum())
            continue
        # Two stalks before the first fruit, one additional branch per sibling.
        if len(stalks) == 2:
            shared = stalks[0]
            clusters.append(0)
        clusters[-1] += 1
        rim = {45: 15, 145: 40}[cols]
        diameter = 2*norm(rings-centres[:, None]).mean(1)
        height = norm(centres[-1]-centres[0])
        cup = norm(centres[rim]-centres[0])
        fruits.append([height, cup, diameter[:rim+1].max(), diameter[rim+4:].max(),
                       cup/height, shared+stalks[-1]])
        stalks.clear()
    keys = ['cup_base_to_tip_mm', 'cup_height_mm', 'cup_diameter_mm', 'nut_diameter_mm',
            'cup_share', 'stalk_path_to_fruit_mm']
    return dict(count=len(fruits), singles=clusters.count(1), pairs=clusters.count(2),
                **{k: stats(v) for k, v in zip(keys, np.array(fruits).T)})


def measure(folder, mode='final'):
    cache = Path(__file__).resolve().parents[1]/'build/oak'/mode
    with np.load(cache/'1.npz') as bole, np.load(cache/'2.npz') as scaffold, \
            np.load(cache/'5.npz') as leaves, np.load(cache/'7.npz') as fruit:
        p = leaves['p']
        span = np.ptp(p, axis=0)
        return dict(height_above_ground_m=round(float(p[:, 1].max()), 4),
                    crown_spread_xz_m=[round(float(span[i]), 4) for i in (0, 2)],
                    bole_area_equivalent_dbh_m=dbh(bole['p'], bole['f']),
                    **limbs(scaffold['p'], scaffold['f']),
                    leaves=foliage(p, leaves['uv'], folder/'textures/oak_leaf_basecolor.png'),
                    acorns=acorns(fruit['p'], fruit['uv']))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    parser.add_argument('--mode',choices=['final','refined'],default='final')
    options = parser.parse_args()
    print(json.dumps(measure(options.folder, options.mode), indent=2, allow_nan=False))
