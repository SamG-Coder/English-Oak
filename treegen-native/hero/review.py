"""Render final Cycles review stills with the saved 4K cameras."""
from pathlib import Path
import sys
import bpy
sys.path.insert(0,str(Path(__file__).resolve().parent))
from studio import cycles

folder=Path(bpy.data.filepath).parent
shots={'Inspection':['forks_06','forks_09','roots_10','roots_11'],
       'Studio':[f'footprint_{i:02}' for i in range(4)],
       'Meadow':['field','moss','knot','sunny','underside','acorns']}
wanted=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
for scene_name, names in shots.items():
    scene=bpy.data.scenes[scene_name]
    bpy.context.window.scene=scene
    cycles(scene,24)
    scene.render.use_persistent_data=False
    for tag in names:
        if wanted and tag not in wanted:
            continue
        if scene_name=='Inspection':
            scene.frame_set(scene.objects[tag]['Frame'])
        scene.camera=scene.objects[tag]
        scene.cycles.samples=64 if tag=='field' else 24 if scene_name=='Meadow' else 12
        scene.render.filepath=str(folder/(tag+'.png'))
        bpy.ops.render.render(write_still=True)
        print('Saved',tag,flush=True)

