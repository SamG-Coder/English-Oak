"""Map wood end faces separately from the bark on the sides of the tubes."""
import numpy as np


def _plane(normal, first_radius):
    """Orient the plane's U direction towards the bark seam."""
    normal = normal / np.linalg.norm(normal, axis=1, keepdims=True)
    y = np.cross(normal, first_radius)
    y /= np.linalg.norm(y, axis=1, keepdims=True)
    if not np.isfinite(y).all():
        raise ValueError('Cannot orient a collapsed ring')
    return normal, np.stack((np.cross(y, normal), y), axis=-1)


def fix_twig_caps(part):
    """Give each twig end a separate, outward-facing planar UV island."""
    name, mat, p, n, uv, c, f = part
    if mat != 'twig':
        raise ValueError('Expected a packed twig part')

    # sculpt.capped emits a fan at constant V on each end of a tapered tube.
    # The lowest vertex index is the fan pivot, including on reversed bases.
    caps = np.ptp(uv[f, 1], axis=1) == 0
    if not caps.any():
        return part
    tri = f[caps]
    start, group, count = np.unique(tri.min(1), return_inverse=True, return_counts=True)
    sides = count + 2
    if not np.isin(sides, (5, 6)).all():
        raise ValueError('Expected pentagonal or hexagonal twig ends')

    # The last side strip ends on a UV seam duplicate. Where rounding made it
    # slightly distinct, match that exact point on the final edge of the fan.
    seam = start + sides
    closing = (tri.max(1) == seam[group]-1) & np.any(p[start] != p[seam], axis=1)[group]
    tri[closing[:, None] & (tri == start[group, None])] = seam[group[closing]]

    # Sum the oriented triangle area vectors to fit one plane to each cut.
    a, b, d = p[tri].astype(np.float64).transpose(1, 0, 2)
    normal = np.zeros((len(start), 3), dtype=np.float64)
    np.add.at(normal, group, np.cross(b-a, d-a))

    # Split the rim so the cylinder keeps its existing UVs, normals and tints.
    src, local = np.unique(tri.ravel(), return_inverse=True)
    ring = np.searchsorted(start, src, side='right')-1
    unique = src != seam[ring]
    center = np.zeros_like(normal)
    np.add.at(center, ring[unique], p[src[unique]])
    center /= sides[:, None]
    radial = p[src]-center[ring]
    normal, basis = _plane(normal, p[start]-center)
    plane = np.einsum('ij,ijk->ik', radial, basis[ring])

    # Each circumference spans one repeat of the bark. Maintain its texel
    # density on the end grain, centering each patch on the original ring.
    radius = np.zeros(len(start))
    np.add.at(radius, ring[unique], np.linalg.norm(radial[unique], axis=1))
    radius /= sides
    mapped = uv[start[ring]] + plane / (2*np.pi*radius[ring, None])
    faces = f.copy()
    faces[caps] = len(p) + local.reshape(-1, 3)
    return (name, mat, np.vstack((p, p[src])), np.vstack((n, normal[ring].astype(n.dtype))),
            np.vstack((uv, mapped.astype(uv.dtype))), np.vstack((c, c[src])), faces)


def fix_limb_caps(part):
    """Rebuild the bole, scaffold or fork end fans around their own centroids.

    These rings can be concave. A fan pivot on the perimeter folds triangles
    over one another, whereas the ring centre sees all of its boundary edges.
    """
    name, mat, p, n, uv, c, f = part
    if name not in ('Bole', 'Scaffold limbs', 'Forks'):
        raise ValueError('Expected a bole, scaffold or fork part')
    # sculpt.capped emits [pivot, i, i+1] for the end, after the side quads.
    # New centre vertices have larger indices than every point on the rim.
    caps = (f[:, 0] < f[:, 1]) & (f[:, 2] == f[:, 1]+1)
    start, count = np.unique(f[caps, 0], return_counts=True)
    if not len(start):
        return part
    blocks = [[p], [n], [uv], [c], [f[~caps]]]
    offset = len(p)
    for sides in np.unique(count+2):
        first = start[count+2 == sides]
        src = first[:, None]+np.arange(sides)
        if not np.array_equal(p[first], p[first+sides]):
            raise ValueError('Limb seam is open')
        rim = p[src]
        center = rim.mean(axis=1, dtype=np.float64, keepdims=True).astype(p.dtype)
        radial = rim.astype(np.float64)-center
        fan = np.cross(radial, np.roll(radial, -1, axis=1))
        normal, basis = _plane(fan.sum(1), radial[:, 0])
        if not np.all((fan*normal[:, None]).sum(-1) > 0):
            raise ValueError('Limb cap folds around its centre')
        radius = np.linalg.norm(radial, axis=2).mean(1)
        repeats = np.abs(uv[first+sides, 0]-uv[first, 0])
        scale = np.maximum(1, repeats)/(2*np.pi*radius)
        origin = uv[first, None]
        mapped = origin + (radial @ basis)*scale[:, None, None]
        color = c[src]
        ids = offset+np.arange(len(src)*(sides+1), dtype=f.dtype).reshape(len(src), -1)
        edge = ids[:, :-1]
        pivot = np.broadcast_to(ids[:, -1:], edge.shape)
        tri = np.stack((pivot, edge, np.roll(edge, -1, axis=1)), axis=-1)
        blocks[0].append(np.concatenate((rim, center), axis=1).reshape(-1, 3))
        blocks[1].append(np.repeat(normal.astype(n.dtype), sides+1, axis=0))
        blocks[2].append(np.concatenate((mapped.astype(uv.dtype), origin), axis=1).reshape(-1, 2))
        blocks[3].append(np.concatenate((color, color.mean(1, keepdims=True)), axis=1).reshape(-1, 3))
        blocks[4].append(tri.reshape(-1, 3))
        offset += ids.size
    return (name, mat, *(np.concatenate(rows, axis=0) for rows in blocks))
