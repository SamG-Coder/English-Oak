"""Set the buttress profile and root exposure before the bark pass (metres, Y up)."""
import numpy as np


def _fade(a, b, t):
    s = np.clip((t-a)/(b-a), 0., 1.)
    return s*s*(3.-2.*s)


def finish_base(p, uv, root):
    """Reshape the refined native rings in place, leaving foliage and DBH unchanged."""
    if root:
        # Shallow surface roots can be almost flush with the ground for over
        # a metre, leaving a wafer of wood and a second island at the tip.
        # Give those roots a convex crown, then turn their tips into the soil.
        mid = p[:,:-1].mean(1)
        radius = np.hypot(mid[:,0], mid[:,2])
        y = p[:,:,1]
        reach = radius[-1]-radius[0]
        shallow = 1.-_fade(.24, .38, y.max())
        if not shallow:
            return
        if reach < 1.1:
            # Bury the thin isolated ends of the smallest lateral rootlets.
            t = np.linspace(0,1,len(p),dtype='f')[:,None]
            y -= .048 * (1.-_fade(.07,.12,y.max())) * (1.-_fade(.46,.79,t))
            return
        # Ring midpoints along a root are unevenly spaced. Work at fixed
        # distances from the bole and preserve the original lateral sweep.
        envelope = _fade(.3,.68,radius)*(1.-_fade(.7,1.94,radius))
        lift = .18*envelope - .052*_fade(1.55,2.0,radius)
        a = np.linspace(0,2*np.pi,p.shape[1],dtype='f')
        crown = (.5-.5*np.cos(a))**2.5
        y += shallow*lift[:,None]*crown
        return

    # Some native columns carry most of their height change in the first
    # ring. Distribute that rise through the base to continue the natural
    # flare and give the bark a consistent resolution down to soil level.
    count = max(3,round((len(p)-1)*.041))
    q = p[:count+1]
    x,y,z = np.moveaxis(q,-1,0)
    t = np.linspace(0,1,count+1,dtype='f')[:,None]
    steepness = _fade(.08,.29, y[round(.19*count)])
    y += (t*y[-1]-y)*steepness*(1.-_fade(.0,.97,t))*.91
    # The strongest radial spread lies below the old vertical shoulders.
    # Keep the adjoining low-profile columns close to their original arc.
    angle = np.arctan2(x[0],z[0])
    ridges = .20+.045*np.sin(7*angle+.71)+.021*np.sin(15*angle-.35)
    s = (1.-_fade(-.10,.45,y))*(1.-_fade(.25,.99,t))*steepness
    scale = 1.+s*ridges/np.maximum(np.hypot(x,z),.1)
    x *= scale
    z *= scale
    uv[:count+1,:,1] -= .145*steepness*(1.-_fade(-.08,.99,t))
