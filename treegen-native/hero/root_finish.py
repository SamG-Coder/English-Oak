"""Continue the bark grain across exposed side-root junctions on the English Oak."""
import numpy as np


def _contact(p, n, uv, parent, child):
    """Locate the visible line where a short root emerges through its parent."""
    main, width, _ = parent
    _, _, faces = child
    # The bark at a candidate surface point is estimated on the tangent plane
    # of its closest parent vertex, using the two derivatives of the ring grid.
    visible = faces[p[faces,1].max(axis=1) > -.025]
    points = np.unique(visible)
    q = p[points]
    src = p[main]
    region = np.flatnonzero(((src >= q.min(0)-.1) & (src <= q.max(0)+.1)).all(1))
    if not len(region):
        return
    near = []
    for start in range(0,len(q),128):
        d = q[start:start+128,None,:]-src[region]
        near.append(region[np.einsum('ijk,ijk->ij',d,d).argmin(1)])
    near = np.concatenate(near)
    delta = q-src[near]
    source = main.start+near
    signed = (delta*n[source]).sum(1)
    distance = np.linalg.norm(delta,axis=1)
    edges = np.stack((visible, np.roll(visible,1,axis=1)),axis=-1).reshape(-1,2)
    a,b = np.searchsorted(points,np.unique(np.sort(edges),axis=0)).T
    crossing = (signed[a]*signed[b]<0) & (distance[a]+distance[b]<.092)
    a,b = a[crossing],b[crossing]
    t = signed[a]/(signed[a]-signed[b])
    keep = q[a,1] + t*(q[b,1]-q[a,1]) > .005
    if keep.sum()<12:
        return

    def slope(data):
        grid = data[main].reshape(-1,width,data.shape[1])
        grad = np.gradient(grid,axis=(0,1))
        return np.stack([g[near//width, near%width] for g in grad],axis=-1)

    def interpolate(data):
        return (data[a]+t[:,None]*(data[b]-data[a]))[keep]

    projection = slope(uv) @ np.linalg.pinv(slope(p))
    parent_uv = uv[source]+np.einsum('ijk,ik->ij',projection,delta)
    return interpolate(uv[points]),interpolate(parent_uv),points,source,distance


def _register(coords, src, dst):
    """Fit two successive shears. Keep one full turn at the buried UV seam."""
    centre = src.mean(0)
    x,y = (coords-centre).T
    u,v = (src-centre).T.astype(float)
    if np.max(np.abs(u))>.29:
        return
    # First align the lengthwise dimension, regularising the fit where the
    # parent intersection is nearly straight. Constrain the stemward slope.
    design = np.column_stack([u,v,np.ones_like(u)])
    fit = np.linalg.solve(design.T@design+np.diag([.0005,.0005,0]),
                          design.T@dst[:,1]+[0,.00044,0])
    if not .45 < fit[1] < 1.6:
        return
    span = x-np.round(x)
    wrap = np.sign(span)*np.minimum(np.abs(span),(.5-np.abs(span))*.29/.21)
    new_v = fit[0]*wrap + fit[1]*y + fit[2]
    # Match the parent's furrows with a smooth offset along that dimension.
    # Redistribute the spare texture width to the root's hidden underside.
    along = design@fit
    if np.ptp(along)<.06:
        return
    knots = np.linspace(along.min(),along.max(),8)
    interp = np.maximum(0,1-np.abs(along[:,None]-knots)/(knots[1]-knots[0]))
    bend = np.diff(np.eye(len(knots)),2,axis=0)
    offset = np.linalg.solve(interp.T@interp+.10*bend.T@bend,interp.T@(dst[:,0]-.53*u))
    # Continue the end slopes beyond the join and ease them to zero. A hard
    # clamp here can collapse triangles on the inside of the root bend.
    section = (new_v-knots[0])/(knots[1]-knots[0])
    h = np.clip(section,0,len(knots)-1)
    i = np.minimum(h.astype(int),len(knots)-2)
    t = h-i
    d = np.gradient(offset)
    shift = (offset[i] + (offset[i+1]-offset[i])*t*t*(3-2*t)
             + t*(1-t)*((1-t)*d[i]-t*d[i+1]))
    tail = np.clip(section-h,-2,2)
    shift += np.where(tail<0,d[0],d[-1])*tail*(1.-.25*np.abs(tail))
    new_u = x-.47*wrap+shift
    return np.column_stack([new_u,new_v])


def finish_roots(part):
    """Edit only the short laterals in a packed root part. Return the join count."""
    _,_,p,n,uv,tint,faces = part
    starts = np.flatnonzero(np.r_[True,faces[1:].min(1)>np.maximum.accumulate(faces[:-1].max(1)),True])
    parent = None
    count = 0
    for first,last in zip(starts,starts[1:]):
        tris = faces[first:last]
        sl = slice(int(tris.min()),int(tris.max())+1)
        width = int(tris[0,2]-tris[0,0]-1)
        root = sl,width,tris
        # TreeGen emits a primary buttress immediately before its side root.
        if parent is None or width >= parent[1]:
            parent = root
            continue
        if p[sl,1].max()<.025:
            continue
        hit = _contact(p,n,uv,parent,root)
        if hit is None:
            continue
        src,dst,points,source,distance = hit
        mapped = _register(uv[sl],src,dst)
        if mapped is None:
            continue
        a,b,c = mapped[tris-sl.start].transpose(1,0,2)
        det = (b[:,0]-a[:,0])*(c[:,1]-a[:,1])-(c[:,0]-a[:,0])*(b[:,1]-a[:,1])
        if det.min()<=1e-8:
            continue
        uv[sl] = mapped
        # Share colour and part of the normal only within the contact band.
        w = np.clip((.067-distance)/.056,0,1)
        w = (w*w*(3-2*w))[:,None]
        tint[points] += .57*w*(tint[source]-tint[points])
        normal = n[points]+.37*w*(n[source]-n[points])
        n[points] = normal/np.linalg.norm(normal,axis=1,keepdims=True)
        count += 1
    return count
