"""Add the complete survey to a fresh studio.py delivery as a third Blender scene."""
from pathlib import Path
import csv
import json
import sys
import bpy
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
from sweep import cycles, lighting, new_camera, setup, stations

ORDER = ['eye','high','crown','zenith','roots','forks','up']


def install():
    if 'Inspection' in bpy.data.scenes or not bpy.data.filepath:
        raise ValueError("Open the freshly built Meadow + Studio file first")
    home=Path(bpy.data.filepath).parent
    studio=bpy.data.scenes['Studio']
    scene=bpy.data.scenes.new("Inspection")
    scene.collection.children.link(bpy.data.collections['English Oak'])
    scene.world=studio.world.copy()
    scene.world.name='Survey light'
    scene.collection.objects.link(studio.objects['Shadow floor'])
    lamps={}
    for obj in studio.objects:
        if obj.type=='LIGHT':
            copy=obj.copy()
            copy.data=obj.data.copy()
            copy.name='Survey '+obj.name
            scene.collection.objects.link(copy)
            lamps[obj.name]=copy

    bpy.context.window.scene=scene
    cycles(scene,12)
    scene.render.resolution_x=3840
    scene.render.resolution_y=2160
    scene.render.filepath='//inspection/frame_'
    lighting(lamps,scene.world)
    table=[]
    for ring in ORDER:
        group=bpy.data.collections.new('Survey • '+ring)
        scene.collection.children.link(group)
        for row in stations(ring,1):
            cam=new_camera(group,row['name'])
            cam.data.display_size=.16
            setup(cam,row)
            frame=len(table)+1
            marker=scene.timeline_markers.new(row['name'],frame=frame)
            marker.camera=cam
            cam['Bearing']=row['azimuth_deg']
            cam['Frame']=frame
            table.append([frame,row['name'],row['azimuth_deg'],*row['position'],row['lens_mm']])
    scene.frame_start=1
    scene.frame_end=len(table)
    scene.camera=bpy.data.objects['eye_00']
    scene.frame_set(1)
    with (home/'frames.csv').open('w',newline='',encoding='utf8') as f:
        w=csv.writer(f)
        w.writerow(['frame','view','azimuth_deg','x_m','y_m','z_m','lens_mm'])
        w.writerows(table)
    bpy.context.window.scene=bpy.data.scenes['Meadow']
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=bpy.data.filepath,compress=True)
    print('Saved cameras',len(table))


def check():
    scene=bpy.data.scenes['Inspection']
    if scene.frame_end!=81 or scene.frame_start!=1:
        raise ValueError('Unexpected camera timeline')
    folder=Path(bpy.data.filepath).parent
    bpy.context.window.scene=scene
    markers={m.frame:m for m in scene.timeline_markers}
    if len(markers)!=81:
        raise ValueError('Missing camera markers')
    cursor=0
    for ring in ORDER:
        for row in json.loads((folder/(ring+'.json')).read_text())['views']:
            cursor+=1
            scene.frame_set(cursor)
            cam=scene.camera
            if cam != markers[cursor].camera or cam.name!=row['name']:
                raise ValueError(f'Timeline index {cursor} shows {cam.name}')
            if not np.allclose(np.asarray(cam.matrix_world),row['camera_to_world'],atol=1e-5,rtol=0):
                raise ValueError('Unexpected pose '+cam.name)
            if abs(cam.data.lens-row['lens_mm'])>1e-5 or cam.data.dof.use_dof:
                raise ValueError('Unexpected focus or lens '+cam.name)
    if cursor!=81:
        raise ValueError('Station total mismatch')
    print('Verified',cursor,'camera markers, transforms and lenses')


if __name__=='__main__':
    if '--check' in sys.argv:
        check()
    else:
        install()

