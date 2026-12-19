"""Grow, detail and package the English Oak using the native C API."""
import argparse
import json
from pathlib import Path
import numpy as np

from native_oak import ROOT, grow
from sculpt import load_height, wood_parts
from canopy import crown
from moss import moss
from acorns import acorns
from oak_glb import _png, write_glb, validate_glb

RECIPE = Path(__file__).with_name('english_oak.json')


def cache(parts, folder):
    folder.mkdir(parents=True, exist_ok=True)
    for i,(name,mat,p,n,u,c,f) in enumerate(parts):
        print(name, len(p), 'vertices', len(f), 'triangles', flush=True)
        np.savez(folder/f'{i}.npz', name=name, mat=mat, p=p, n=n, uv=u, c=c, f=f)


def reference(dll, seed, folder):
    # The untouched balanced preset, except for locking the seed.
    parts = []
    folder.mkdir(parents=True, exist_ok=True)
    for mat,(p,n,uv,c,f,tex) in zip(['bark','leaf'],grow(dll, {'seed':seed},True)):
        for key, role in [('colour','basecolor'), ('normal','normal'), ('orm','roughness')]:
            pix = tex[key][::-1]
            if key == 'normal':
                pix = pix[:,:,:3]
            if key == 'orm':
                pix = np.repeat(pix[:,:,1:2],3,axis=2)
            (folder/f'oak_{mat}_{role}.png').write_bytes(_png(pix))
        parts.append((mat, mat, p, n, uv, c, f))
    cache(parts,folder)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--out', type=Path, default=ROOT.parent/'Oak')
    ap.add_argument('--dll',type=Path, default=ROOT/'build/Release/treegen.dll')
    ap.add_argument('--draft',action='store_true')
    ap.add_argument('--refined',action='store_true',help='Apply the corrections from the 4K inspection')
    ap.add_argument('--reference',action='store_true')
    ap.add_argument('--skip-glb',action='store_true')
    args = ap.parse_args()
    if args.refined and args.draft:
        ap.error('The inspection corrections use the full resolution ring layout')
    cfg = json.loads(RECIPE.read_text())
    work = ROOT/'build/oak'
    if args.reference:
        reference(args.dll,cfg['seed'],work/'reference')
    wood,leaves = grow(args.dll,cfg)
    tex = args.out/'textures'
    heights = load_height(tex/'oak_bark_height.png')
    parts,twigs,axes,tips = wood_parts(wood,heights,args.draft)
    sprays,leaf_count = crown(leaves,twigs,axes,tips,cfg['seed'],args.draft)
    parts += sprays
    parts.append(moss(parts,cfg['seed']))
    parts.append(acorns(axes,cfg['seed']))
    if args.refined:
        # Preserve the shoot placement and the moss scatter while repairing
        # local joints and giving each terminal face its own texture space.
        from tip_detail import finish_forks
        from root_finish import finish_roots
        from cap_uv import fix_twig_caps, fix_limb_caps
        parts[3] = finish_forks(parts[3])
        from wood_finish import finish_junctions
        finish_junctions(parts)
        print("Root seams matched",finish_roots(parts[0]),flush=True)
        for index in (1,2,3):
            parts[index] = fix_limb_caps(parts[index])
        parts[4] = fix_twig_caps(parts[4])
    cache(parts,work/('draft' if args.draft else 'refined' if args.refined else 'final'))
    stats = dict(species='English Oak', recipe=cfg, native_leaves=len(leaves[0])//6, leaves=leaf_count,
                 vertices=sum(len(part[2]) for part in parts),triangles=sum(len(part[-1]) for part in parts),
                 bounds_m_y_up=[np.min([part[2].min(0) for part in parts],0).tolist(),
                                np.max([part[2].max(0) for part in parts],0).tolist()])
    print(stats, flush=True)
    if not args.draft:
        if not args.skip_glb:
            target = args.out/'English Oak.glb'
            write_glb(target,tex,parts)
            print(validate_glb(target))
        (args.out/'specimen.json').write_text(json.dumps(stats,indent=2)+'\n')


if __name__ == '__main__':
    main()

