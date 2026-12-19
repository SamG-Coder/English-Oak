"""Local cleanup of the two exposed unions of the low bough, seed 5221."""
import numpy as np
from sculpt import faces, length, smooth, unit


def _first_grid(part):
    """Read the first strip before cap UV vertices are split."""
    f = part[-1]
    cols = int(f[0,2]-1)
    end = np.flatnonzero(f[:,2] == f[:,0]+2)[0]
    rows = 1+int(end)//(2*(cols-1))
    return tuple(v[:rows*cols].reshape(rows,cols,-1) for v in part[2:-1])


def _outward(p):
    core = p[:,:-1]
    side = np.roll(core,-1,axis=1)-np.roll(core,1,axis=1)
    return unit(np.cross(side,np.gradient(core,axis=0)))


def _seat(p,n):
    # The back of the first limb grazes the trunk twice, leaving a
    # square step. Recess that sector until it clears the broken ridge.
    radius = p-p[:,:-1].mean(1,keepdims=True)
    angle = np.linspace(0.,2*np.pi,p.shape[1],dtype='f')
    arc = np.cos(angle-.35)
    weight = np.exp((arc-1.)/.084)
    t = np.linspace(0.,1.,len(p),dtype='f')[:,None]
    band = weight*(1.-smooth(.024,.13,t))
    p -= .093*band[:,:,None]*unit(radius)
    g = _outward(p)
    prev = n[:,:-1]
    blend = smooth(.0,.35,band[:,:-1,None])*.81
    blend *= (g*prev).sum(2,keepdims=True) > 0
    prev[:] = unit(prev+blend*(g-prev))
    p[:,-1] = p[:,0]
    n[:,-1] = n[:,0]


def _join(part, parent):
    """Sweep the fork over its parent down to a buried elliptical footprint."""
    p,n,uv,c = _first_grid(part)
    rings = parent[:,:-1].mean(1)
    origin = p[0,:-1].mean(0)
    k = int(np.argmin(length(rings-origin)))
    if k < 2 or k+2 >= len(rings):
        return part
    axis = unit(rings[k+2]-rings[k-2])
    origin = rings[k]+axis*((origin-rings[k])@axis)
    r = length(parent[k,:-1]-rings[k]).mean()
    # Keep ring five and all wood beyond it, including the original tips.
    stop = 5
    target = p[stop]
    centre = target[:-1].mean(0)
    stem = unit(centre-origin)
    out = unit(stem-(stem@axis)*axis)
    side = np.cross(axis,out)
    slope = (stem@axis)/(stem@out)
    offset = target-centre
    arc = (offset@side)*1.68/r
    normal = np.cos(arc[:,None])*out + np.sin(arc[:,None])*side
    run = r*slope+1.68*(offset@(axis-slope*out))
    foot = origin+axis*run[:,None]+.77*r*normal
    # At the collar the grain turns along the surface before it leaves the
    # parent. Carry the original tangent at the other end of the curve.
    control_a = foot + .54*r*normal
    control_b = target - .16*unit(p[stop+1]-target)
    t = np.linspace(0.,1.,stop+11,dtype='f')[:,None,None]
    s = 1.-t
    q = s**3*foot+3*s*s*t*control_a+3*s*t*t*control_b+t**3*target
    ns = _outward(q)
    ns = unit(ns + (n[stop:stop+1,:-1]-ns)*smooth(.75,1.,t))
    ns = np.concatenate((ns,ns[:,:1]),axis=1)
    # Give the longer arcs more texture height without rotating the U seam.
    dist = np.cumsum(length(np.diff(q,axis=0)),axis=0)
    back = np.concatenate((dist[-1:],dist[-1:]-dist),axis=0)
    tex = np.repeat(uv[stop:stop+1],len(q),axis=0)
    tex[:,:,1:] -= (.35*back+.65*back.mean(1,keepdims=True))/1.3
    pigment = c[:1]*s+c[stop:stop+1]*t
    q[:,-1] = q[:,0]
    cols = p.shape[1]
    patch = []
    for v,a in zip(part[2:-1],(q,ns,tex,pigment)):
        patch.append(np.concatenate([a[:-1].reshape(-1,v.shape[-1]),v[stop*cols:]]).astype(v.dtype))
    f = part[-1]
    ix = np.vstack((faces(len(q),cols),f[stop*(cols-1)*2:]+(len(q)-1-stop)*cols))
    return (*part[:2],*patch,ix.astype(f.dtype))


def finish_junctions(parts):
    """Call after fork taper and before cap splitting on the high-detail oak."""
    p,n,_,_ = _first_grid(parts[2])
    q = _first_grid(parts[3])[0]
    if (p.shape != (201,81,3) or q.shape != (23,17,3) or
            np.linalg.norm(q[0,:-1].mean(0)-[-2.57,2.635,-.654]) > .025):
        return
    _seat(p,n)
    parts[3] = _join(parts[3],p)

