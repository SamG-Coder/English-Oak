"""Rephotograph a saved English Oak from a calibrated Cycles camera rig."""
import argparse
import json
import math
from pathlib import Path
import sys
import time

import bpy
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
from studio import aim, cycles

# Distances in metres. 0 degrees faces the oak from -Y, 90 from +X.
RINGS = {
    # count, azimuth offset, horizontal radius, altitude, target, width
    "roots": (12, 0, 5.1, 1.02, (-.12,0,.83), 5.65),
    "forks": (12, 0, 5.0, 1.27, (-.45,0,3.43), 6.0),
    "eye": (24, 0, 34.5, 1.62, (-.30,0,6.23), 26.85),
    "high": (16, 11.25, 26.5, 28.5, (-.30,0,5.74), 31.6),
    "crown": (8, 0, 11.2, 37.5, (-.30,0,5.55), 36.7),
    "zenith": (1, 0, 0, 40.0, (-.30,0,5.55), 36.8),
    "up": (8, 22.5, 2.9, .65, (-.30,0,5.55), 8.9),
}


def stations(ring, step):
    count, offset, radius, altitude, target, width = RINGS[ring]
    for index in range(0,count,step):
        angle = offset+360*index/count
        a = math.radians(angle)
        cx, cy = target[:2] if ring in ('eye','crown','high','zenith') else (0,0)
        yield dict(ring=ring, index=index, azimuth_deg=angle,
                   name=f'{ring}_{index:02}', width_m=width, focus=target,
                   position=[cx+radius*math.sin(a),cy-radius*math.cos(a),altitude])


def setup(camera, row):
    camera.location = row['position']
    if row['ring']=='zenith':
        camera.rotation_euler = (0,0,0)
    else:
        aim(camera,row['focus'])
    camera.data.lens = 36*math.dist(row['position'],row['focus'])/row['width_m']
    bpy.context.view_layer.update()
    row['lens_mm'] = camera.data.lens
    row['camera_to_world'] = np.asarray(camera.matrix_world).tolist()


def lighting(lamps, world):
    # Keep the lighting stationary across stations. Move the studio's close
    # lights outside the canopy to avoid bright patches where they cross it.
    for name, pos, power, spread in [
        ('Bark rake',(-11,-6,3),980,6), ('Open sky',(-7,-13,10),1700,10),
        ('Canopy rim',(7,13,14),3050,9)]:
        lamp=lamps[name]
        lamp.location=pos
        lamp.data.energy=power
        lamp.data.size=spread
        aim(lamp,(0,0,4))
    lamps['Afternoon sun'].data.energy=3.5
    lamps['Afternoon sun'].data.angle=.17
    world.node_tree.nodes.get('Background').inputs[1].default_value=.89


def new_camera(group, name):
    cam=bpy.data.objects.new(name,bpy.data.cameras.new(name))
    group.objects.link(cam)
    cam.data.sensor_fit='HORIZONTAL'
    cam.data.sensor_width=36
    cam.data.clip_start=.02
    cam.data.clip_end=1700
    cam.data.dof.use_dof=False
    return cam


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('destination',type=Path)
    ap.add_argument('--width',type=int,default=3840)
    ap.add_argument('--samples',type=int,default=12)
    ap.add_argument('--rings',nargs='+',choices=RINGS,default=list(RINGS))
    ap.add_argument('--step',type=int,default=1)
    ap.add_argument('--names',nargs='+')
    ap.add_argument('--resume',action='store_true')
    opt=ap.parse_args(sys.argv[sys.argv.index('--')+1:])
    root=opt.destination.resolve()
    root.mkdir(parents=True,exist_ok=True)
    scene=bpy.data.scenes['Studio']
    bpy.context.window.scene=scene
    cycles(scene,opt.samples)
    lighting(scene.objects,scene.world)
    scene.render.resolution_x=opt.width
    scene.render.resolution_y=round(opt.width*9/16)
    scene.render.image_settings.compression=12
    scene.render.use_persistent_data=True
    cam=new_camera(scene.collection,'Survey')
    scene.camera=cam
    for ring in opt.rings:
        rows=list(stations(ring,opt.step))
        for row in rows:
            setup(cam,row)
        index=dict(frame=[scene.render.resolution_x,scene.render.resolution_y],sensor_mm=36,
                   max_samples=opt.samples,world='Blender Z up, metres, camera looks down local -Z with +Y up',
                   blender=bpy.app.version_string,views=rows)
        if not opt.names:
            (root/f'{ring}.json').write_text(json.dumps(index,indent=2)+'\n')
        for row in rows:
            name=row['name']
            if opt.names and name not in opt.names:
                continue
            out=root/(name+'.png')
            if opt.resume and out.exists() and out.read_bytes()[-8:-4]==b'IEND':
                continue
            setup(cam,row)
            scene.render.filepath=str(out)
            start=time.perf_counter()
            bpy.ops.render.render(write_still=True)
            print(f'CAMERA {name} {time.perf_counter()-start:.2f} s',flush=True)


if __name__=='__main__':
    main()

