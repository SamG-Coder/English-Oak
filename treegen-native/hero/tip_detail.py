"""Reshape the heavy descending forks of a veteran oak before planar cap UVs."""
import numpy as np


def _fade(lo, hi, v):
    s = np.clip((v-lo)/(hi-lo), 0., 1.)
    return s*s*(3.-2.*s)


def finish_forks(part):
    """Keep the graft and shoot axes fixed while reducing the conical silhouette."""
    name, mat, p, n, uv, tint, f = part
    if name != 'Forks':
        raise ValueError('Expected the packed oak forks')
    # All secondary forks share a grid, followed by one fan on the last ring.
    # Read the stride and first fan from the indices, including in draft builds.
    cols = int(f[0, 2] - f[0, 0] - 1)
    fan = np.flatnonzero(f[:, 2] == f[:, 0]+2)
    if not len(fan) or cols < 4:
        raise ValueError('Expected tube grids before cap splitting')
    rows = 1 + int(fan[0])//(2*(cols-1))
    if len(p) != len(fan)*rows*cols:
        raise ValueError('Unexpected secondary fork layout')
    rings = p.reshape(-1, rows, cols, 3)
    axis = rings[:, :, :-1].mean(2, keepdims=True)
    d = np.linalg.norm(np.diff(axis[:, :, 0], axis=1), axis=2)
    run = np.cumsum(np.column_stack([np.zeros(len(d)), d]), axis=1)
    reach = np.maximum(run[:, -1], 1e-6)
    drop = (axis[:, 0, 0, 1] - axis[:, -1, 0, 1])/reach
    girth = np.linalg.norm(rings[:, 1, :-1] - axis[:, 1], axis=2).mean(1)
    # Limit the correction to thick, drooping boughs carrying many lateral shoots.
    amount = _fade(.065, .124, girth)*_fade(.04, .165, drop)*_fade(.9, 1.85, reach)
    active = amount > 0
    if not active.any():
        return part
    t = run[active]/reach[active, None]
    # Shed material early as laterals emerge, then keep a little wood at the
    # last bud so that the returning shoot meets a rounded joint.
    loss = .46*_fade(.06, .63, t)*(1.-_fade(.78, 1.02, t))
    bud = .34*_fade(.93, 1., t)
    scale = 1.+amount[active, None]*(bud-loss)
    mid = axis[active]
    q = mid + (rings[active]-mid)*scale[:, :, None, None]
    q[:, :, -1] = q[:, :, 0]
    across = np.roll(q[:, :, :-1], -1, axis=2) - np.roll(q[:, :, :-1], 1, axis=2)
    normal = np.cross(across, np.gradient(q[:, :, :-1], axis=1))
    normal /= np.maximum(1e-12, np.linalg.norm(normal, axis=-1, keepdims=True))
    out_p = rings.copy()
    out_n = n.reshape(rings.shape).copy()
    out_p[active] = q
    out_n[active, :, :-1] = normal
    out_n[active, :, -1] = normal[:, :, 0]
    return name, mat, out_p.reshape(p.shape), out_n.reshape(n.shape), uv, tint, f
