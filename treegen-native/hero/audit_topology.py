"""Audit an oak NPZ cache without Blender, rendering or asset modifications.

Run with Blender's bundled Python, e.g. python hero/audit_topology.py build/oak/final
The JSON uses TreeGen's Y-up positions and bottom-left UVs before glTF export.
Counts refer to triangles, except vertex counts. Normals are tested against
triangle winding at the centroid. Opposing normals can indicate a fold, a tube
cap sharing side normals, or intentional vegetation shading. Above ground means
at least one vertex has positive height. Areas include both hidden and exposed
geometry, measured on one side before opacity masking.
"""
import argparse
import json
from pathlib import Path

import numpy as np


DEFAULT_CACHE = Path(__file__).resolve().parents[1] / 'build/oak/final'


def wood_caps(f):
    """Recognize paired triangles from sculpt.faces, leaving just the end fans.

    Uses the index layout, independent of UVs, limb resolution and fan size.
    The paired side triangles are (i, i+1, j+1) and (i, j+1, j).
    """
    a, b, c = f[:-1].T
    d, e, g = f[1:].T
    pairs = (b == a+1) & (c >= a+4) & (d == a) & (e == c) & (g+1 == c)
    sides = np.zeros(len(f), dtype=bool)
    sides[:-1] |= pairs
    sides[1:] |= pairs
    return ~sides


def audit_part(path):
    with np.load(path, allow_pickle=False) as data:
        name, material = str(data['name']), str(data['mat'])
        p, n, uv, f = (data[k] for k in ('p', 'n', 'uv', 'f'))
    if (not p.size or p.shape != (len(p), 3) or n.shape != p.shape
            or uv.shape != (len(p), 2) or f.shape != (len(f), 3) or not len(f)):
        raise ValueError(f'{path} has empty or mismatched mesh arrays')
    if f.dtype.kind not in 'iu' or f.min() < 0 or f.max() >= len(p):
        raise ValueError(f'{path} has invalid triangle indices')
    if not all(np.isfinite(a).all() for a in (p, n, uv)):
        raise ValueError(f'{path} has nonfinite coordinates')

    used = np.zeros(len(p), dtype=bool)
    used[f] = True
    report = dict(name=name, material=material, vertices=len(p),
                  unused_vertices=int((~used).sum()),
                  zero_normals=int(np.count_nonzero(~n.any(axis=1))))
    caps = wood_caps(f) if material in ('bark', 'twig') else None
    if caps is not None:
        report['caps'] = {}
        report['sides'] = {}
    for start in range(0, len(f), 100_000):
        batch = slice(start, start+100_000)
        tri = f[batch]
        # Subtract after conversion so small triangles retain their full precision.
        a, b, c = p[tri].astype(np.float64).transpose(1, 0, 2)
        cross = np.cross(b-a, c-a)
        area = np.linalg.norm(cross, axis=1)*.5
        alignment = np.einsum('ij,ij->i', cross, n[tri].sum(1, dtype=np.float64))
        u, v, w = uv[tri].astype(np.float64).transpose(1, 0, 2)
        s, t = v-u, w-u
        det = s[:, 0]*t[:, 1] - s[:, 1]*t[:, 0]
        bad = dict(degenerate=area == 0, opposing_normals=alignment < 0,
                   collapsed_uv=det == 0, negative_uv=det < 0)
        bad['opposing_above_ground'] = bad['opposing_normals'] & (
            np.maximum(np.maximum(a[:, 1], b[:, 1]), c[:, 1]) > 0)

        def tally(dest, mask):
            selected = area if mask is None else area[mask]
            dest['triangles'] = dest.get('triangles', 0)+len(selected)
            dest['area_m2'] = dest.get('area_m2', 0.)+float(selected.sum())
            for key, bits in bad.items():
                hit = bits if mask is None else bits & mask
                dest[key] = dest.get(key, 0)+int(hit.sum())
                if key in ('opposing_normals', 'opposing_above_ground', 'collapsed_uv'):
                    field = key+'_area_m2'
                    dest[field] = dest.get(field, 0.)+float(area[hit].sum())

        tally(report, None)
        if caps is not None:
            tally(report['caps'], caps[batch])
            tally(report['sides'], ~caps[batch])
    report['nondegenerate'] = report['triangles']-report['degenerate']
    if material == 'leaf':
        report['flipped_leaf_uv'] = report['negative_uv']
        report['flipped_leaf_normals'] = report['opposing_normals']
        report['collapsed_leaf_uv'] = report['collapsed_uv']
    return report


def audit(cache):
    paths = sorted(cache.glob('*.npz'))
    if not paths:
        raise ValueError(f'No NPZ meshes found in {cache}')
    parts = [audit_part(path) for path in paths]
    totals = {}
    for part in parts:
        for key, value in part.items():
            if isinstance(value, (int, float)):
                totals[key] = totals.get(key, 0)+value
    # A mirrored UV island on wood or a stylized moss normal is not a failure.
    failures = [key for key in ('degenerate', 'zero_normals', 'flipped_leaf_uv',
                                'flipped_leaf_normals', 'collapsed_leaf_uv') if totals.get(key)]
    return dict(totals=totals, failures=failures, parts=parts)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('cache', type=Path, nargs='?', default=DEFAULT_CACHE)
    result = audit(parser.parse_args().cache)
    print(json.dumps(result, indent=2, allow_nan=False))
    raise SystemExit(int(bool(result['failures'])))
