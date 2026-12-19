"""Project every cached oak vertex through the full-tree sweep cameras.

Run from the repository with Blender's Python (NumPy only).
  python hero/check_framing.py --planned
  python hero/check_framing.py ../Oak/scan
  python hero/check_framing.py ../Oak/scan/before --step 2 --cache build/oak/before-sweep

Negative margins mean clipping. Measurements include transparent leaf margins
and buried wood. The intentional detail crops are excluded.
"""
import argparse
import ast
import json
import math
from pathlib import Path

import numpy as np


HERE = Path(__file__).resolve().parent
FULL_TREE = ('eye', 'high', 'crown', 'zenith')
EDGES = ('left', 'right', 'bottom', 'top')


def read_rings():
    # Keep this check runnable without importing bpy.
    for node in ast.parse((HERE / 'sweep.py').read_text(encoding='utf8')).body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == 'RINGS'
                                                for t in node.targets):
            return ast.literal_eval(node.value)
    raise ValueError('Missing literal RINGS in sweep.py')


def plan(spec, index):
    count, offset, radius, height, target, span = spec
    theta = math.radians(offset + 360 * index / count)
    eye = np.array([target[0] + radius * math.sin(theta),
                    target[1] - radius * math.cos(theta), height])
    back = eye - target
    distance = np.linalg.norm(back)
    back /= distance
    right = np.array([math.cos(theta), math.sin(theta), 0.]) if radius else np.array([1., 0., 0.])
    pose = np.eye(4)
    pose[:3] = np.column_stack([right, np.cross(back, right), back, eye])
    return pose, 36 * distance / span


def cameras(ring, spec, step, folder, width):
    names = [f'{ring}_{i:02d}' for i in range(0, spec[0], step)]
    if folder is None:
        return (width, round(width * 9 / 16)), 36, {
            name: plan(spec, i * step) for i, name in enumerate(names)}
    data = json.loads((folder / f'{ring}.json').read_text(encoding='utf8'))
    views = data['views']
    if sorted(v['name'] for v in views) != names or any(v['ring'] != ring for v in views):
        raise ValueError(f'Unexpected or missing stations for {ring}, expected {names}')
    return data['frame'], data['sensor_mm'], {
        v['name']: (np.array(v['camera_to_world'], dtype=float), v['lens_mm']) for v in views}


def vertices(cache):
    files = sorted(cache.glob('*.npz'))
    if [path.stem for path in files] != list('01234567'):
        raise ValueError(f'Expected eight oak meshes in {cache}')
    parts = []
    for path in files:
        with np.load(path) as arrays:
            p = arrays['p']
        if p.ndim != 2 or p.shape[1] != 3 or not len(p) or not np.isfinite(p).all():
            raise ValueError(f'Invalid coordinates in {path}')
        # TreeGen is Y-up. Match the Blender mesh conversion in studio.coords.
        parts.append(p[:, [0, 2, 1]].T)
    points = np.ascontiguousarray(np.concatenate(parts, axis=1), dtype=np.float64)
    points[1] *= -1
    return points


def margins(points, pose, focal_mm, sensor_mm, frame):
    """Extreme signed distances to the four boundaries in pixel units."""
    w, h = frame
    if pose.shape != (4, 4) or not np.isfinite(pose).all() or not np.allclose(pose[3], [0, 0, 0, 1]):
        raise ValueError('Invalid camera matrix')
    if not np.isfinite([w, h, focal_mm, sensor_mm]).all() or min(w, h, focal_mm, sensor_mm) <= 0:
        raise ValueError('Invalid camera intrinsics')
    # A horizontal sensor fit and square pixels give the same scale on both axes.
    focal_px = focal_mm * w / sensor_mm
    transform = np.linalg.inv(pose)
    result = np.full(4, np.inf)
    # Project all vertices in cache-sized batches, with no random sampling.
    # At positive depth the perspective extrema of each triangle occur at vertices.
    batch = 131072
    for start in range(0, points.shape[1], batch):
        local = np.einsum('ij,jk->ik', transform[:3, :3], points[:, start:start + batch])
        local += transform[:3, 3, None]
        x, y, z = local
        if z.max() > -.02 or z.min() < -1700:
            raise ValueError('Geometry outside the near/far clipping planes')
        x /= -z
        y /= -z
        result = np.minimum(result, [w/2 + x.min()*focal_px, w/2 - x.max()*focal_px,
                                     h/2 + y.min()*focal_px, h/2 - y.max()*focal_px])
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path, nargs='?', help='Folder with exported ring JSON files')
    parser.add_argument('--planned', action='store_true', help='Use the planned rig in sweep.py')
    parser.add_argument('--width', type=int, default=3840, help='Planned mode only')
    parser.add_argument('--cache', type=Path, default=HERE.parent / 'build/oak/final')
    parser.add_argument('--rings', nargs='+', choices=FULL_TREE, default=FULL_TREE)
    parser.add_argument('--step', type=int, default=1)
    args = parser.parse_args()
    if args.planned == (args.folder is not None) or args.step < 1:
        parser.error('Specify either --planned or a folder. Step must be positive.')
    points = vertices(args.cache)
    specs = read_rings()
    print(f'Vertices per view {points.shape[1]:,}  |  source {args.folder or "planned"}')
    print('Ring     Frame      Views      Left    Right   Bottom      Top    Closest station')
    bad = []
    for ring in args.rings:
        frame, sensor, poses = cameras(ring, specs[ring], args.step, args.folder, args.width)
        rows = np.array([margins(points, pose, focal, sensor, frame) for pose, focal in poses.values()])
        i, j = np.unravel_index(rows.argmin(), rows.shape)
        worst = list(poses)[i]
        values = ' '.join(f'{v:8.2f}' for v in rows.min(axis=0))
        print(f'{ring:8} {frame[0]}x{frame[1]:<4} {len(rows):5}  {values}    {worst} {EDGES[j]}', flush=True)
        for name, row in zip(poses, rows):
            for edge, value in zip(EDGES, row):
                if value < 0:
                    bad.append(f'{name} {edge} {value:.2f} px')
    print('Cropped edges', len(bad))
    for crop in bad:
        print(crop)
    return int(bool(bad))


if __name__ == '__main__':
    raise SystemExit(main())
