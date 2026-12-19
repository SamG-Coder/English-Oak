"""Fine tufts sampled over the lobes and shoulders where moss has taken hold."""
import numpy as np
from sculpt import unit, length, smooth, grain


def moss(wood, seed):
    rng = np.random.default_rng(seed+241)
    # Six small leaves, three triangles per leaf. Limit cost if the root
    # surface grows substantially when adjusting the native recipe.
    leaves = 6
    patches = []
    for _,_,p,n,_,c,f in wood[:3]:
        # Sample by exposed area, independently of the tessellation.
        keep = (p[f[:,0],1] < 1.76) & (p[f[:,0],1]>.01) & (n[f[:,0],1]>-.27)
        ids = f[keep]
        a,b,d = p[ids].transpose(1,0,2)
        cross = np.cross(b-a,d-a)
        area = .5*length(cross)[:,0]
        x,y,z = a.T
        spread = grain(5*x,6*y,5*z)*.29 + grain(23*x,25*y,22*z)*.15
        # Bark colour carries the moss mask from sculpt(). Noise can
        # interrupt a colony but should not grow large tufts on bare bark.
        green = 1-c[ids[:,0],2]/np.maximum(c[ids[:,0],1],.05)
        weight = smooth(.22,.61,green+spread)*smooth(.20,.57,green)
        weight *= .33+.67*smooth(-.1,.7,n[ids[:,0],1])
        weight *= (unit(cross)*n[ids[:,0]]).sum(1)>.25
        prob = weight*area
        if prob.sum()>0:
            patches.append((p,n,ids,prob))

    sources = []
    total = sum(float(patch[3].sum()) for patch in patches)
    if total <= 0:
        raise ValueError("Oak needs an exposed moss-bearing surface to place the tufts")
    density = min(4500, 36000/total)
    for p,n,ids,prob in patches:
        count = int(density*float(prob.sum()))
        ids = ids[rng.choice(len(ids), count, p=prob/prob.sum())]
        bary = rng.dirichlet([1,1,1],count).astype('f')[:,:,None]
        # Use one common attachment point per tuft, directly on the
        # sampled triangle. Follow the displacement even in a narrow crack.
        a,b,d = p[ids].transpose(1,0,2)
        face = unit(np.cross(b-a,d-a))
        normal = unit(.77*face+.23*unit((n[ids]*bary).sum(1)))
        sources.append(((p[ids]*bary).sum(1),normal))
    anchor,n = [np.concatenate(fields) for fields in zip(*sources)]
    m = len(anchor)
    a = unit(np.cross(n,np.eye(3,dtype='f')[np.abs(n).argmin(axis=1)]))
    b = unit(np.cross(n,a))

    def rand(lo,hi,count=leaves):
        return rng.uniform(lo,hi,(m,count,1)).astype('f')

    theta = rand(0,2*np.pi,1)+2.4*np.arange(leaves,dtype='f')[None,:,None]+rand(-.26,.26)
    side = a[:,None]*np.cos(theta)+b[:,None]*np.sin(theta)
    width = np.cross(side,n[:,None])
    # A narrow stalk rises out of the bark, expands to a shoulder, then
    # bends outwards to a slightly asymmetric tip. Scale down high on the bole.
    scale = 1-.46*smooth(.52,1.46,anchor[:,1,None,None])
    size = rand(.0028,.0066,1)*rand(.57,1.17)*scale
    lean = rand(.17,.77)
    stalk = n[:,None]*np.cos(lean)+side*np.sin(lean)
    lean += rand(.15,.63)
    blade = n[:,None]*np.cos(lean)+side*np.sin(lean)
    base = np.broadcast_to(anchor[:,None],side.shape)
    shoulder = base+.43*size*stalk
    wing = width*size*rand(.066,.118)
    tip = shoulder+.57*size*blade+wing*rand(-.42,.42)
    left = tip-wing*.14-blade*size*rand(.025,.087)
    p = np.stack([base,shoulder-wing,shoulder+wing,left,tip+wing*.14],axis=2)
    low = np.cross(width,stalk)
    high = np.cross(width,blade)
    mid = unit(low+high)
    normals = np.stack([low,mid,mid,high,high],axis=2)
    uv = np.tile(np.array([[.5,0],[0,.43],[1,.43],[.43,.95],[.57,1]],dtype='f'),(m*leaves,1))
    col = rand(.57,1.06,1)*np.array([.113,.145,.029],dtype='f')
    col[:,:,:1] *= rand(.81,1.18,1)
    col = col*rand(.69,1.21)
    col = col[:,:,None,:]*np.array([.22,.63,.69,1.04,1.11],dtype='f')[None,None,:,None]
    start = np.arange(m*leaves,dtype=np.int32)[:,None,None]*5
    f = start+np.array([[0,2,1],[1,2,4],[1,4,3]],dtype=np.int32)
    return ('Moss tufts','moss',p.reshape(-1,3),normals.reshape(-1,3),uv,col.reshape(-1,3),f.reshape(-1,3))

