"""Surface detail for the old English Oak. Operates in TreeGen's metre / Y-up space."""
from pathlib import Path
import numpy as np
import OpenImageIO as oiio
from root_detail import finish_base


def length(v):
    return np.sqrt((v*v).sum(-1, keepdims=True))


def unit(v):
    return v / np.maximum(length(v), 1e-12)


def smooth(a, b, x):
    t = np.clip((x-a)/(b-a), 0, 1)
    return t*t*(3-2*t)


def faces(rows, cols, count=1):
    i = np.arange(count*rows*cols, dtype=np.int32).reshape(count, rows, cols)[:, :-1, :-1].reshape(-1, 1, 1)
    return (i+np.array([[0, 1, 1+cols], [0, 1+cols, cols]], dtype=np.int32)).reshape(-1, 3)


def capped(rows, cols, count=1, base=True):
    """Close the ends of short tubes. The final column duplicates the first."""
    i = np.arange(1,cols-2,dtype=np.int32)
    fan = np.column_stack([i*0,i,i+1])
    start = (np.arange(count,dtype=np.int32)*rows*cols)[:,None,None]
    tip = start+(rows-1)*cols
    caps = [(tip+fan).reshape(-1,3)]
    if base:
        caps.append((start+fan[:,::-1]).reshape(-1,3))
    return np.vstack([faces(rows,cols,count),*caps])


def pack(name, mat, pieces):
    offset, inds = 0, []
    for p, n, uv, tint, f in pieces:
        inds.append(f.astype(np.int32)+offset)
        offset += p.size//3
    arrays = [np.concatenate([piece[j].reshape(-1, d) for piece in pieces]).astype('f') for j,d in enumerate([3,3,2,3])]
    return name, mat, *arrays, np.concatenate(inds)


def load_height(path):
    # Reduce the displacement band to features the mesh can resolve.
    src = oiio.ImageInput.open(str(path))
    if not src:
        raise OSError(str(path))
    gray = src.read_image(0, 0, 0, 1, oiio.FLOAT)[:, :, 0]
    src.close()
    # A separate reduction for each branch order avoids aliasing on the smaller limbs.
    result = []
    for dim in [512, 256, 128]:
        gray = gray.reshape(dim, len(gray)//dim, dim, len(gray)//dim).mean(axis=(1, 3))
        result.append(gray[::-1].copy() - .5)
    return result


def sample(tile, uv):
    s = len(tile)
    coord = uv*s - .5
    ij = np.floor(coord).astype(np.int32)
    a, b = np.moveaxis(coord-ij, -1, 0)
    x, y = np.moveaxis(ij % s, -1, 0)
    x1, y1 = (x+1)%s, (y+1)%s
    return ((tile[y,x]*(1-a)+tile[y,x1]*a)*(1-b) + (tile[y1,x]*(1-a)+tile[y1,x1]*a)*b).astype('f')


def spline(data, x, wrap=False):
    """Cubic interpolation through the original rings and branch collars."""
    i = np.floor(x).astype(int)
    t = (x-i).astype('f')[:, None, None]
    inds = i[None,:] + np.arange(-1, 3)[:,None]
    a, b, c, d = data[inds % (len(data)-1) if wrap else inds.clip(0,len(data)-1)]
    return b+.5*t*((c-a)+t*(2*a-5*b+4*c-d+t*(3*(b-c)+d-a)))


def refine(data, rows, cols):
    # Unwrap the U coordinate before interpolating through the seam.
    loop = np.round(data[0,-1,6]-data[0,0,6])
    data[:,:,6] -= np.linspace(0, loop, data.shape[1])
    data = spline(data, np.linspace(0, len(data)-1, rows))
    data = spline(data.swapaxes(0,1), np.linspace(0,data.shape[1]-1,cols), True).swapaxes(0,1).copy()
    data[:,:,6] += np.linspace(0, loop, cols)
    return data


def grain(x,y,z):
    # Object-space colour variation. The surface normal maps carry the fine grain.
    return (.5*np.sin(x*3.51+y*1.32+2.9*z+1.34*np.sin(z*4.3-y*.98)) +
            .31*np.cos(z*5.6-y*4.31+x*3.4+1.13*np.sin(4*x+y*.6)) +
            .19*np.sin(x*13.21+y*7.51-z*10.27+np.cos(y*12.32+z*4.1)))


def branch_ridges(centre, p, uv, depth, tint, collars):
    """Deflect the grain around each native branch footprint in trunk space."""
    path = centre[:,0]
    arc = np.r_[0, np.cumsum(length(np.diff(path, axis=0))[:,0])]
    axis = unit(np.gradient(path, axis=0))
    phase = np.linspace(0, 2*np.pi, p.shape[1], dtype='f')
    for foot in collars:
        origin = foot.mean(0)
        j = np.argmin(length(path-origin))
        # Measure the footprint across and along the local, leaning bole.
        offset = origin-path[j]
        lateral = unit(np.cross(axis[j],offset))
        facing = np.cross(lateral,axis[j])
        spoke = p[j,:-1]-path[j]
        radius = float(length(spoke).mean())
        if radius < .16 or offset@facing < .3*radius:
            continue
        width = np.max(np.abs((foot-origin)@lateral))
        height = np.max(np.abs((foot-origin)@axis[j]))
        # The footprint wraps around the trunk. Use arc length so grain
        # does not reverse at the silhouette or jump across the UV seam.
        angle = np.arcsin(np.clip(width/radius,.1,.92))
        mid = phase[np.argmax(unit(spoke)@facing)]
        x = ((phase-mid+np.pi)%(2*np.pi)-np.pi)[None,:]/angle
        band = slice(*np.searchsorted(arc,arc[j]+np.array([-2.25,2.25])*height))
        y = (arc[band,None]-arc[j])/height
        rho = np.sqrt(x*x+y*y)
        bulge = np.exp(-((rho-.97)/.28)**2)
        crease = np.exp(-((rho-.75)/.115)**2)
        depth[band] += width*(.073*bulge-.025*crease)
        tint[band] *= (1-.19*crease)[:,:,None]
        uv[band,:,0] -= .12*angle*x*(1-smooth(.48,2.2,rho))


def sculpt(data, order, maps, index, collars=()):
    """Grow ridges, healed wounds, moss and exposed grain over a native limb."""
    root, trunk = order == -1, order == 0
    p, n, uv, tint = np.split(data, [3,6,8], axis=-1)
    if trunk or root:
        finish_base(p, uv, root)
    n = unit(n)
    centre = p[:,:-1].mean(1, keepdims=True)
    r = length(p-centre)[...,0].mean(1,keepdims=True)
    x, y, z = np.moveaxis(p, -1, 0)
    a = np.linspace(0, np.pi*2, p.shape[1], dtype='f')[None,:]
    f = np.linspace(0, 1, p.shape[0], dtype='f')[:,None]
    wave = grain(x, y, z)
    ripple = grain(x*4, y*3, z*4)
    flake = grain(x*15, y*13, z*15)
    if trunk:
        # The callus rolls around the dark centre of a former branch. Bend the
        # UVs with the wood so the longitudinal furrows flow around each wound.
        depth = .022*wave + .005*ripple
        bruise = np.ones_like(x)
        for angle,h,scale in [(4.48,1.42,.155), (5.65,2.02,.112), (2.54,1.78,.205),
                              (1.03,.92,.103), (3.72,3.16,.112), (4.86,1.09,.046)]:
            u = (np.mod(a-angle+np.pi, 2*np.pi)-np.pi)*.53/scale
            v = (y-h)/scale
            u = u+.13*np.sin(v*2.1)+.055*ripple
            rho = np.sqrt(u*u+.46*v*v)+.076*ripple+.039*flake
            rim = np.exp(-((rho-.91)/.24)**2)
            fissure = np.exp(-((rho-.60)/.12)**2)
            cavity = 1-smooth(.16,.67,rho*1.29)
            depth += scale*(.27*rim-.18*fissure-.61*cavity+.12*np.exp(-rho*rho*.55))
            bruise *= 1-.36*fissure-.77*cavity
            uv[:,:,0] -= .21*scale*u*np.exp(-rho*rho*.52)
            uv[:,:,1] += .14*scale*v*np.exp(-rho*rho*.65)
        tint *= bruise[:,:,None]
        # Longitudinal ridges taper into the first forks.
        depth += (.012*np.sin(7*a+1.85*y+wave)+.005*np.sin(18*a+y*3.2+ripple)) * smooth(4,0,y)
        uv[:,:,0] += .027*wave + .004*ripple
        uv[:,:,1] += .042*wave + .009*ripple
    else:
        depth = r*(.042*wave+.012*ripple+.021*np.sin(a*5+f*8.5+index))
        uv[:,:,0] += .023*wave+.007*ripple
        uv[:,:,1] += .029*wave
        if order == 1:
            # Pull the inside edge of the collar into the weathered trunk.
            inset = min(.058,.24*float(r[0,0]))
            p -= n*(inset*(1-smooth(0,.058,f)))[:,:,None]
            depth *= smooth(0,.10,f)
    # Keep a continuous wrap while limiting compression around deep knots
    # and the tight bend where a limb emerges from its collar.
    if trunk or order == 1:
        loops = round(float(uv[0,-1,0]-uv[0,0,0]))
        regular = uv[:,:,0].mean(1,keepdims=True)+np.linspace(-loops/2,loops/2,uv.shape[1])
        uv[:,:,0] = .45*uv[:,:,0]+.55*regular
        uv[:,:,1] = .45*uv[:,:,1]+.55*uv[:,:,1].mean(1,keepdims=True)
        if trunk:
            branch_ridges(centre, p, uv, depth, tint, collars)
    elif root:
        arc = np.cumsum(length(np.diff(p,axis=1))[...,0],axis=1)
        uv[:,1:,0] = .35*uv[:,1:,0]+.65*(uv[:,:1,0]+arc/np.maximum(arc[:,-1:],1e-7))
        uv[:,:,1] = .35*uv[:,:,1]+.65*uv[:,:,1].mean(1,keepdims=True)
    if maps:
        h = sample(maps[0 if trunk else 1 if root or order == 1 else 2], uv)
        depth += h*np.minimum(.032,.13*r)
    else:
        h = ripple*.15
    depth *= smooth(.0,.096,y) * smooth(.007,.065,r)
    if root:
        depth *= smooth(.0,.055,y)
    # Patchy olive moss in sheltered grooves and on upward facing shoulders.
    w = (.52*wave+.30*ripple+.26*flake+.3*n[:,:,1]-.06*n[:,:,0]-.26*h)
    moss = smooth(.09,.53,w+.35-.54*np.minimum(y,1.5))*(1-smooth(.9,2.3,y))
    moss += (1-moss)*smooth(.34,.77,w)*smooth(.0,.53,n[:,:,1])
    lichen = smooth(.42,.7, .42*ripple-.33*wave+.29*flake+.28*h)
    depth += .008*moss*smooth(.01,.18,y)*(1 if root else smooth(.014,.082,r))
    p += n*depth[:,:,None]
    if root:
        # The tips burrow at different depths. Keep a short skirt underground so
        # the root does not end in a flat spike when planted on undulating soil.
        p[:,:,1] -= (.042+.026*wave+.012*ripple)*smooth(.33,.0,y)
        p[:,:,1] -= .067*smooth(.56,.94,f)
        p[:,:,1] += smooth(.16,.51,f)*(.034*wave+.016*ripple)
    elif trunk:
        p[:,:,1] -= .068*smooth(.15,.0,y)
    elif order==2:
        foot = p[0,:-1].mean(0)
        p[0] = foot+(p[0]-foot)*.77
    # Avoid making naturally deep shadow a second time in a path tracer.
    tint = np.power(np.maximum(tint,.025),.49) * (1+.12*wave+.066*ripple+.039*flake)[:,:,None]
    tint *= (1-.15*(1-smooth(0,.18,y)))[:,:,None]
    tint *= 1+moss[:,:,None]*np.array([-.39,.023,-.68],dtype='f')
    tint += lichen[:,:,None]*np.array([.32,.46,.37],dtype='f')
    # Normals across the seam use the same two neighbours on both copies.
    ds = np.roll(p[:,:-1],-1,1)-np.roll(p[:,:-1],1,1)
    ds = np.concatenate([ds,ds[:,0:1]], axis=1)
    dt = np.gradient(p,axis=0)
    geo = unit(np.cross(ds,dt))
    agree = (geo*n).sum(-1,keepdims=True)
    geo = np.where(agree>0, geo, n)
    n = unit(geo*.83+n*.17)
    p[:,-1], n[:,-1], tint[:,-1] = p[:,0], n[:,0], tint[:,0]
    tri = faces(*p.shape[:2]) if root else capped(*p.shape[:2],base=False)
    return p, n, uv, tint, tri


def wood_parts(wood, maps, draft=False):
    p,n,uv,c,tri,_ = wood
    # Native limbs are emitted as strips of quads, with duplicate seam vertices.
    # Read their boundaries from the actual index stream, not vertex offsets.
    first, last = tri[::2,0].astype(int), tri[::2,2].astype(int)
    bounds = np.flatnonzero(np.r_[True,first[1:]>last[:-1], True])
    raw = np.concatenate([p,n,uv,c],axis=1)
    collars = [p[first[a]:first[a]+32] for a in bounds[:-1] if last[a]-first[a]-1 == 33]
    groups = [[],[],[],[]]
    shoots = []
    tips = []
    for idx,(a,b) in enumerate(zip(bounds,bounds[1:])):
        cols = last[a]-first[a]-1
        data = raw[first[a]:last[b-1]+1].reshape(-1,cols,11)
        if (len(data)-1)*(cols-1) != b-a:
            raise ValueError("Unexpected native oak ring topology")
        if idx == 0:
            order, rows, wide = 0, 1369, 577
        elif cols in (9,13):
            order, rows, wide = -1, (129 if cols==13 else 49), (65 if cols==13 else 33)
        elif cols == 33:
            order, rows, wide = 1, (201 if idx<1100 else 97), (81 if idx<1100 else 49)
        elif cols == 15:
            order, rows, wide = 2, 23, 17
        elif cols == 7:
            shoots.append(data)
            continue
        else:
            raise ValueError(f"Unknown limb with {cols} columns")
        if order in (1,2):
            # Retain the end of the axis as a continuous support for late growth.
            rings = data[-7:,:-1,:3].mean(1)
            if order==1 or np.linalg.norm(rings[-1]-rings[0])>.52:
                tips.extend([rings]*(6 if order==1 else 2))
            if order==2 and np.linalg.norm(data[-1,:-1,:3].mean(0)-data[0,:-1,:3].mean(0))>2.7:
                tips.extend([data[1:8,:-1,:3].mean(1)]*3)
        if draft:
            rows, wide = max(len(data), rows//4+1), max(cols, wide//3+1)
        fine = refine(data.copy(),rows,wide)
        groups[order+1].append(sculpt(fine, order, maps, idx, collars))
    parts = [pack(title, m, pcs) for (title,m),pcs in zip([
        ('Surface roots','bark'), ('Bole','bark'), ('Scaffold limbs','bark'), ('Forks','twig')],groups)]
    grid = np.stack(shoots)
    p,n,uv,c = np.split(grid,[3,6,8],axis=-1)
    spine = p[:,:,:-1].mean(axis=2)
    # TreeGen's fine tips were hair-thin at full height. Preserve their paths
    # and the leaf axils, imposing a minimum radius from the base to the buds.
    centre = spine[:,:,None,:]
    delta = p-centre
    radius = np.linspace(.00325,.00115,p.shape[1],dtype='f')[None,:,None,None]
    p = centre+unit(delta)*np.maximum(length(delta),radius)
    twig = (p,n,uv, np.maximum(.27,c)**.4, capped(*grid.shape[1:3],len(grid)))
    return parts, twig, spine, np.stack(tips)

