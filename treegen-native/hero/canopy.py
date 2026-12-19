"""Oak leaves and lateral growth attached to the TreeGen shoot axes."""
import numpy as np
from sculpt import unit, length, smooth, pack, faces, grain, capped


def offshoots(spines, rng, terminal=False):
    # Opposing secondary sprays spring from staggered axils on the existing shoots.
    # Sampling the actual segment ensures that their feet stay attached.
    axis_id = np.repeat(np.arange(len(spines)), rng.integers(1, 4, len(spines)))
    m = len(axis_id)
    def rand(lo,hi):
        return rng.uniform(lo,hi,(m,1)).astype('f')
    t = rand(.15,.96)*(spines.shape[1]-1)
    i = t[:,0].astype(int)
    a = spines[axis_id,i]
    b = spines[axis_id,i+1]
    stem = unit(b-a)
    base = a+(b-a)*(t-i[:,None])
    sky = np.array([[0,1,0]],dtype='f')
    side = unit(np.cross(stem,sky))
    phase = rand(0,6.28318)
    run = unit(stem*rand(.25,1.01)+side*np.sin(phase)+np.cross(stem,side)*np.cos(phase)+sky*.12)
    span = rand(.23,.59) if terminal else rand(.135,.40)
    extent = run*span
    u = np.linspace(0,1,5,dtype='f')[None,:,None]
    path = base[:,None]+u*extent[:,None]+np.sin(u*np.pi)*(span*(sky*.11+side*rand(-.12,.12)))[:,None]
    path[:,1:] += span[:,None]*rng.normal(0,.018,path[:,1:].shape)
    count = rng.integers(9,19,m) if terminal else rng.integers(5,12,m)
    bare = rng.random(m)<.068
    count[bare] = 0
    # A failed flush leaves a short woody spur. Reuse its existing bend and
    # azimuth to vary the length without disturbing any living leaf positions.
    spur = .035+.075*(.5+.5*np.sin(phase[bare]*3))
    path[bare] = base[bare,None]+(path[bare]-base[bare,None])*(spur/span[bare])[:,None]
    span[bare] = spur
    d = unit(np.gradient(path,axis=1))
    side = unit(np.cross(d,sky))
    roll = np.linspace(0,2*np.pi,6,dtype='f')[None,None,:,None]
    frame = side.copy()
    for j in range(1,d.shape[1]):
        prev = frame[:,j-1]
        frame[:,j] = unit(prev-(prev*d[:,j]).sum(1,keepdims=True)*d[:,j])
    n = frame[:,:,None]*np.cos(roll)+np.cross(d,frame)[:,:,None]*np.sin(roll)
    twig = path[:,:,None]+n*(.00075+span[:,None,None]*.008*(1-.91*u[:,:,None]))
    uv = np.empty(twig.shape[:-1]+(2,),dtype='f')
    uv[:,:,:,0] = roll[:,:,:,0]/(2*np.pi)
    uv[:,:,:,1] = u*3.5+phase[:,None]
    rgb = np.empty_like(twig)
    rgb[:] = [1.07, .85, .57]
    rgb[bare] = [.80, .65, .52]
    branchlets = (twig,n,uv,rgb,capped(5,6,m))
    k = np.repeat(np.arange(m), count)
    rank = np.arange(len(k))-np.repeat(np.cumsum(count)-count, count)
    along = .12+.875*((rank+rng.uniform(.17,.99,len(k)))/count[k])**.84
    i = (along*4).astype(int)
    a = path[k,i]
    b = path[k,i+1]
    foot = a + (b-a)*(along[:,None]*4-i[:,None])
    phi = (phase[k]+rank[:,None]*2.4).astype('f')
    radius = np.cos(phi)*side[k,i]+np.sin(phi)*np.cross(d[k,i],side[k,i])
    blade = unit(.66*d[k,i]+radius+.19*sky)
    size = rng.uniform(.079,.146,(len(k),1))
    return branchlets,(foot,blade*size,unit(np.cross(blade,sky)))


def blades(foot, blade, side, rng, rows):
    """A full ridge, curved tips, small twists, and a petiole planted on the shoot."""
    m = len(foot)
    def rand(lo,hi):
        return rng.uniform(lo,hi,(m,1,1)).astype('f')
    size = np.clip(length(blade),.069,.182)[:,None]
    d = unit(blade)
    up = np.array([0,1,0],dtype='f')
    across = unit(np.cross(d,up))
    side = unit(side-d*(side*d).sum(-1,keepdims=True))
    # The upper faces favour the sky. Rolls and occasional hanging leaves break up
    # sheets of specular reflection through the crown.
    side *= np.where((side*across).sum(-1,keepdims=True)<0,-1,1)
    side = unit(side*.63+across*.37)
    d, side = d[:,None], side[:,None]
    axis = np.cross(side,d)
    roll = rand(-.57,.57)
    side = side*np.cos(roll)+axis*np.sin(roll)
    axis = np.cross(side,d)
    s = np.tile(np.array([-1,0,1],dtype='f'), rows)[None,:,None]
    t = np.repeat(np.linspace(0,1,rows,dtype='f'),3)[None,:,None]
    w = (t-.035)/.93
    twist = rand(-.54,.54)*w
    fold = np.abs(s)*rand(.075,.29)+s*twist
    lift = rand(.024,.137)*np.sin(np.pi*w)-rand(.04,.24)*w*w
    mid = w*d + axis*lift + up*rand(-.12,.035)*w*w
    pos = foot[:,None]+size*(mid+.382*(side*s+axis*fold))
    pos = pos.reshape(m,rows,3,3)
    # Place the first opaque texel of the petiole on the twig after curling.
    root = pos[:,0,1]+(.035-.004)/.992*(rows-1)*(pos[:,1,1]-pos[:,0,1])
    pos += (foot-root)[:,None,None]
    across = np.gradient(pos,axis=2)
    along = np.gradient(pos,axis=1)
    normals = unit(np.cross(across,along))
    tile = rng.integers(0,4,(m,1,1))
    uv = np.empty((m,rows*3,2),dtype='f')
    uv[:,:,:1] = .5*((tile%2)+.5+.494*s)
    uv[:,:,1:] = .5*((tile//2)+.004+.992*t)
    # Group colour shifts on branch and spray scales, with scattered old blades.
    x,y,z = foot.T
    exposure = smooth(2,10,y)*.55+smooth(2,7,np.sqrt(x*x+z*z))*.45
    group = grain(.6*x,.6*y,.6*z)+grain(1.72*x,1.72*y,1.72*z)*.39
    gold = smooth(.39,1.23,group)*.49+exposure*.30+rand(-.12,.13).ravel()
    old = rng.random(m)<.016
    tint = np.column_stack([.8+gold*.88, .91+gold*.29, 1.025-.52*gold])
    tint[old] *= [1.85, .67, .55]
    tint *= (.86+.24*exposure+.09*group+rand(-.22,.22).ravel())[:,None]
    rgb = np.broadcast_to(tint[:,None,:].astype('f'),uv.shape[:-1]+(3,))
    return pos, normals, uv, rgb, faces(rows,3,m)


def crown(leaves, twigs, spines, tips, seed, draft=False):
    p = leaves[0].reshape(-1,6,3)
    rng = np.random.default_rng(seed+894)
    branchlets, young = offshoots(spines, rng)
    native = p[:,1], p[:,4]-p[:,1], p[:,2]-p[:,0]
    starts = np.concatenate([native[0], young[0]]).astype('f')
    axes = np.concatenate([native[1], young[1]]).astype('f')
    sides = np.concatenate([native[2], young[2]]).astype('f')
    chunks = []
    for j in range(0,len(starts),16000):
        sl = slice(j,j+16000)
        chunks.append(blades(starts[sl],axes[sl],sides[sl],rng,3 if draft else 5))
    terminal, shoots = offshoots(tips,rng,True)
    chunks.append(blades(*[a.astype('f') for a in shoots],rng,3 if draft else 5))
    # Concentrate a second flush at the sunlit ends of the outer shoots.
    # Leave the lower, sheltered forks and the windows between limbs open.
    x,y,z = spines[:,-1].T
    exposed = (y > 5.15) | ((x*x+z*z > 24) & (y > 3.95))
    summer, flush = offshoots(spines[exposed,-4:],rng,True)
    chunks.append(blades(*[a.astype('f') for a in flush],rng,3 if draft else 5))
    parts = [pack("Twigs and lateral shoots","twig",[twigs,branchlets,terminal,summer]),
             pack("Summer foliage","leaf",chunks)]
    return parts, len(starts)+len(shoots[0])+len(flush[0])

