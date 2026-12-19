"""Summer English Oak fruit on long, branched peduncles. Y up and metres."""
import numpy as np

from sculpt import faces, pack, smooth, unit


UP = np.array([0., 1., 0.])


def ring_basis(axis, count):
    a = np.arange(count)*2*np.pi/count
    side = unit(np.cross(axis, np.eye(3)[np.abs(axis).argmin()]))
    return a, np.cos(a[:, None])*side + np.sin(a[:, None])*np.cross(axis, side)


def shell(p, rgb):
    """Close both ends with fans and split the UV seam after computing normals."""
    rows, cols = p.shape[:2]
    axis = np.gradient(p, axis=0)
    n = unit(np.cross(np.roll(p,-1,axis=1)-np.roll(p,1,axis=1), axis))
    lo, hi = rows*(cols+1), rows*(cols+1)+1
    j = np.arange(cols, dtype=np.int32)
    last = (rows-1)*(cols+1)+j
    f = np.vstack((faces(rows,cols+1),
                   np.column_stack((j+1,j,j*0+lo)),
                   np.column_stack((last,last+1,j*0+hi))))

    def closed(grid, caps=None):
        if caps is None:
            caps = grid[[0,-1]].mean(axis=1)
        return np.vstack((np.concatenate((grid,grid[:,:1]),axis=1).reshape(-1,3),caps))

    s, t = np.meshgrid(np.linspace(0,1,cols+1), np.linspace(.01,.99,rows))
    uv = np.vstack((np.column_stack((s.ravel(),t.ravel())), [[.5,0],[.5,1]]))
    rings = p[[0,-1]]
    radii = rings - rings.mean(axis=1,keepdims=True)
    caps = unit(np.cross(radii,np.roll(radii,-1,axis=1)).sum(axis=1))*np.array([[-1],[1]])
    n[[0,-1]] = unit(n[[0,-1]] + .55*caps[:,None])
    return closed(p), closed(n,caps), uv, closed(rgb), f


def peduncle(a, b, bend, thickness, rng, detailed):
    t = np.linspace(0,1,10 if detailed else 6)[:,None,None]
    path = a + (b-a)*t + bend*4*t*(1-t)
    angle, radial = ring_basis(unit(b-a), 14 if detailed else 7)
    radius = thickness*(.72 + .46*(2*t-1)**4) * (1+.055*np.sin(4*angle))[:,None]
    rgb = np.array([.122,.133,.028]) * rng.uniform(.71,1.29,(*radius.shape[:2],1))
    rgb *= .67 + .33*np.sin(np.pi*t)
    return shell(path+radius*radial,rgb)


def fruit(root, axis, size, ripeness, rng, detailed):
    """The cup lip and nut share a ring. Local dimensions are in millimetres."""
    count, steps = (144,8) if detailed else (44,3)
    a, radial = ring_basis(axis,count)
    phase = rng.uniform(0,2*np.pi)
    # Scale rows gain more bracts as the cup widens. An angled, pointed free
    # edge casts a shallow crease on the next bract, with a lighter dry tip.
    rank = np.arange(steps*5+1)[:,None] / steps
    u = rank/5
    drift = .095*np.sin(3*a+phase+u*1.4)+.061*np.sin(6*a-2*phase+rank*.65)
    scales = np.zeros((len(rank),count))
    tip = np.zeros_like(scales)
    for row, number in enumerate((7,10,13,15,16)):
        wa = number*a + row*2.81+phase + .54*np.sin(3*a+2*phase+row)
        wa = wa + .31*np.cos(5*a-row-1.4*phase) + .43*(rank-row)
        across = np.abs(np.sin(.5*wa))
        end = rank-row-.97+drift+.41*across**1.55
        lift = smooth(-1.09,-.13,end)*(1-smooth(-.085,.10,end))
        strength = (1-.83*across**1.67)*(.91+.18*np.sin(5*a+phase+row*1.6))
        scales = np.maximum(scales,lift*strength)
        tip += np.exp(-((end+.09)/.095)**2)*strength
    h = u*1.54+.065*drift
    relief = (.52*scales+.052*np.sin(19*a+rank*1.6+phase))*smooth(0,.57,rank)*(1-smooth(4.77,5,rank))
    r = 1.1+7.45*np.sin(h)+relief*np.sin(h)
    rim = .14*np.cos(4*a+phase)+.088*np.sin(13*a-phase)
    z = 8.65*(1-np.cos(h))+rim*u-relief*np.cos(h)
    shade = (.38+.82*scales+.18*tip)*rng.uniform(.75,1.25,r.shape)
    cup = np.array([.156,.118,.044])+(.15-ripeness)*np.array([-.055,.031,.019])
    rgb = shade[...,None]*cup + tip[...,None]*[.064,.047,.028]
    # Frosted margin, a narrow shadow under the cup, then olive skin with
    # the pale stripes that persist until the acorn ripens.
    profile = np.array([
        [8.69,8.47], [8.85,8.12], [8.62,7.71], [9.17,7.86],
        [11,8.15], [14,8.31], [17,8.16], [20,7.71],
        [23,6.94], [25,6.02], [26.9,4.44], [28,2.48],
        [28.33,1.14], [28.4,.61], [29.15,.36], [29.44,.2]
    ])
    if detailed:
        # Smooth the glossy part with a cubic, stopping at the hard style.
        rings = np.linspace(3,12,37)
        ring = rings.astype(int)
        t = (rings-ring)[:,None]
        b, c, d, e = [profile[ring+k] for k in (-1,0,1,2)]
        contour = c+.5*t*(d-b+t*(2*b-5*c+4*d-e+t*(3*(c-d)+e-b)))
        profile = np.vstack((profile[:3],contour,profile[13:]))
    y, w = profile[:,0:1], profile[:,1:2]
    height = np.clip((y-8.62)/20,0,1)
    ribs = np.cos(a*16+phase+.93*np.sin(5*a)+.56*height)
    stripe = (.5+.5*ribs)**6
    swell = np.sin(np.pi*height)
    w = w*(1+.004*ribs+.011*np.cos(3*a-.8*height+phase)+
           .03*swell*np.cos(2*a+phase)+.03*swell*np.sin(phase+3*height))
    y = y + rim*(1-height)**6
    # Green at the collar, with an uneven bloom and a little russet near the style.
    color = np.array([.089,.166,.021])+ripeness*np.array([.133,-.048,.007])
    bloom = .6*np.sin(4*a+phase+3*height)+.4*np.sin(9*a-2*phase-5*height)
    skin = color + smooth(.17,.94,height+.175*bloom)[...,None]*[.091,.019,.014]
    skin *= (.92+.21*stripe+.075*bloom+.038*np.cos(29*a+phase+height))[...,None]
    grain = rng.uniform(0,1,(*w.shape,1))
    skin *= .91+.18*grain
    skin *= 1-smooth(.965,1,grain)*[.41,.59,.48]
    skin *= (.64+.36*smooth(.0,.13,height))[...,None]
    skin[:3] = cup*np.array([1.27,.92,.44])[:,None,None]
    skin[3] *= .82
    skin[-3:] *= np.array([.48,.26,.15])[:,None,None]
    rgb = np.vstack((rgb,skin))
    radius, length = np.vstack((r,w)), np.vstack((z,y))
    length = length*(1+rng.uniform(-.085,.065))
    bend = (length[...,None]/30.)**2*radial[0]*rng.uniform(-.76,.76)
    p = root + size*.001*(length[...,None]*axis+radius[...,None]*radial+bend)
    return shell(p,rgb)


def acorns(spines, seed):
    """Attach clusters directly to segments of the native twig centre lines."""
    rng = np.random.default_rng(seed+18456)
    # Two fruiting sprays on the sunward lower boughs, located by the
    # shoot tips in this specimen. A changed branch order still finds them.
    tips = spines[:,-1]
    sites = []
    for point, t, az in [((-2.842,3.131,3.810),.30,.51), ((-4.929,3.074,3.549),.95,.20)]:
        d = np.linalg.norm(tips-point,axis=1)
        if d.min()<.01:
            sites.append((d.argmin(),t,unit(np.array([az,-.53,.93]))*.075,True))
    radius = np.linalg.norm(tips[:,[0,2]],axis=1)
    weight = (.16+smooth(2.5,6,radius))**2
    for i, *_ in sites:
        weight[i] = 0
    for i in rng.choice(len(spines),min(len(spines),58)-len(sites),
                        replace=False,p=weight/weight.sum()):
        out = unit(tips[i]*[1,0,1])
        cross = np.cross(UP,out)
        way = unit(out + cross*rng.uniform(-1.5,1.5) - UP*rng.uniform(.32,1.56))
        sites.append((i,rng.uniform(.08,.91),way*rng.uniform(.042,.078),False))

    pieces = []
    for k,(i,t,delta,detailed) in enumerate(sites):
        a,b = spines[i,-2:].astype(float)
        root = a + t*(b-a)
        side = unit(np.cross(UP,delta))
        fork = root+.67*delta+.007*UP
        pieces.append(peduncle(root,fork,.004*UP+.002*side,.00126,rng,detailed))
        colors = rng.uniform(.1,.7)
        for sign in ((-1,1) if k<30 else (0,)):
            base = root + delta + sign*(.010*side + .0055*UP)
            axis = unit(-UP+.30*sign*side+.19*unit(delta))
            pieces.append(peduncle(fork,base+.0008*axis,.002*UP,.00093,rng,detailed))
            size = (1.03 if sign<0 else .88) if detailed else rng.uniform(.72,1.02)
            pieces.append(fruit(base,axis,size,colors-.1*sign,rng,detailed))
    return pack('Acorns','acorn',pieces)
