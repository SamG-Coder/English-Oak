"""Build the editable asset and render it in Cycles, using Blender in background mode."""
import argparse
import sys
from pathlib import Path
import math
import numpy as np
import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT/'build/oak'
sys.path.insert(0,str(ROOT/'hero'))


def options():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out',type=Path,default=ROOT.parent/'Oak')
    ap.add_argument('--mode',choices=['reference','draft','final','refined'],default='final')
    ap.add_argument('--save',action='store_true')
    ap.add_argument('--save-only',action='store_true')
    ap.add_argument('--width',type=int,default=2560)
    ap.add_argument('--samples',type=int,default=48)
    ap.add_argument('--shots',nargs='+',default=['portrait'])
    ap.add_argument('--preview',action='store_true')
    ap.add_argument('--flat-output',action='store_true',help='Keep render PNGs beside the saved scene')
    ap.add_argument('--sun',type=float,default=32)
    ap.add_argument('--rotation',type=float,default=238)
    return ap.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else sys.argv[1:])


def cycles(scene,samples):
    scene.render.engine = 'CYCLES'
    pref = bpy.context.preferences.addons['cycles'].preferences
    for backend in ('OPTIX','CUDA','HIP','METAL'):
        try:
            pref.compute_device_type = backend
            pref.refresh_devices()
        except TypeError:
            continue
        if any(d.type==backend for d in pref.devices):
            for d in pref.devices:
                d.use = d.type==backend
            scene.cycles.device = 'GPU'
            break
    scene.cycles.samples = samples
    scene.cycles.max_bounces = 5
    scene.cycles.diffuse_bounces = 3
    scene.cycles.glossy_bounces = 2
    scene.cycles.transparent_max_bounces = 48
    scene.cycles.use_denoising = True
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = .016
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGB'
    scene.render.resolution_percentage = 100
    scene.render.use_persistent_data = True
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.look = 'AgX - Medium High Contrast'
    scene.view_settings.exposure = .35


def material(mat,folder):
    if mat in ('acorn','moss'):
        m = bpy.data.materials.new('Oak • '+mat)
        m.use_nodes = True
        nt = m.node_tree
        bs = nt.nodes.get('Principled BSDF')
        bs.inputs['Roughness'].default_value = .83 if mat=='moss' else .54
        color = nt.nodes.new('ShaderNodeVertexColor')
        color.layer_name = 'Pigment'
        color.location = (-430,250)
        if mat=='acorn':
            color.location=(-685,200)
            pos = nt.nodes.new('ShaderNodeNewGeometry')
            pos.location=(-1120,-30)
            fine = nt.nodes.new('ShaderNodeTexNoise')
            fine.location=(-911,-30)
            fine.inputs['Scale'].default_value = 1080
            fine.inputs['Detail'].default_value = 4.2
            nt.links.new(pos.outputs[0],fine.inputs[0])
            patina = nt.nodes.new('ShaderNodeValToRGB')
            patina.location=(-664,-25)
            patina.color_ramp.elements[0].position=.26
            patina.color_ramp.elements[0].color=(.17,.074,.025,1)
            patina.color_ramp.elements[1].position=.62
            patina.color_ramp.elements[1].color=(.94,1.04,.83,1)
            nt.links.new(fine.outputs[0],patina.inputs[0])
            mask = nt.nodes.new('ShaderNodeMixRGB')
            mask.location=(-333,285)
            mask.blend_type='MULTIPLY'
            mask.inputs[0].default_value=.31
            nt.links.new(color.outputs[0],mask.inputs[1])
            nt.links.new(patina.outputs[0],mask.inputs[2])
            nt.links.new(mask.outputs[0],bs.inputs['Base Color'])
            bump = nt.nodes.new('ShaderNodeBump')
            bump.location=(-340,-172)
            bump.inputs['Strength'].default_value=.11
            bump.inputs['Distance'].default_value=.00013
            nt.links.new(fine.outputs[0],bump.inputs['Height'])
            nt.links.new(bump.outputs[0],bs.inputs['Normal'])
        else:
            nt.links.new(color.outputs[0],bs.inputs['Base Color'])
        m.diffuse_color = (.12,.16,.025,1) if mat=='moss' else (.3,.23,.065,1)
        return m
    is_leaf = mat=='leaf'
    tag = 'leaf' if is_leaf else 'bark'
    m = bpy.data.materials.new({'bark':'Oak • Weathered bark','twig':'Oak • Young branches','leaf':'Oak • Summer leaves'}[mat])
    m.use_nodes = True
    m.diffuse_color = (.12,.23,.034,1) if is_leaf else (.16,.108,.078,1)
    nt = m.node_tree
    nt.nodes.clear()
    link = nt.links.new
    def node(kind,x,y):
        n = nt.nodes.new('ShaderNode'+kind)
        n.location = x,y
        return n
    def tex(role,y):
        n = node('TexImage',-1040,y)
        n.image = bpy.data.images.load(str(folder/f'oak_{tag}_{role}.png'),check_existing=True)
        if role!='basecolor':
            n.image.colorspace_settings.name = 'Non-Color'
        return n
    base, normal, rough = tex('basecolor',600),tex('normal',-70),tex('roughness',215)
    colour = node('VertexColor',-720,800)
    colour.layer_name = 'Pigment'
    tint = node('MixRGB',-475,590)
    tint.blend_type = 'MULTIPLY'
    tint.inputs[0].default_value = 1
    link(base.outputs['Color'],tint.inputs[1])
    link(colour.outputs['Color'],tint.inputs[2])
    bump = node('NormalMap',-530,-65)
    bump.inputs['Strength'].default_value = {'bark':.71,'leaf':.82,'twig':.37}[mat]
    link(normal.outputs[0],bump.inputs['Color'])
    bs = node('BsdfPrincipled',-155,460)
    link(tint.outputs[0],bs.inputs['Base Color'])
    link(rough.outputs[0],bs.inputs['Roughness'])
    link(bump.outputs[0],bs.inputs['Normal'])
    bs.inputs['IOR'].default_value = 1.44 if is_leaf else 1.47
    shaded = bs.outputs[0]
    if is_leaf:
        m.surface_render_method='DITHERED'
        # Thin tissue transmits diffuse light, while the waxy coat reflects the sky.
        transmitted = node('BsdfTranslucent',180,-170)
        yellow = node('MixRGB',-105,-285)
        yellow.blend_type = 'MULTIPLY'
        yellow.inputs[0].default_value = 1
        yellow.inputs[2].default_value = (1.78,1.64,.91,1)
        link(tint.outputs[0],yellow.inputs[1])
        link(yellow.outputs[0],transmitted.inputs[0])
        link(bump.outputs[0],transmitted.inputs['Normal'])
        mix = node('MixShader',420,215)
        mix.inputs[0].default_value = .34
        link(bs.outputs[0],mix.inputs[1])
        link(transmitted.outputs[0],mix.inputs[2])
        clear = node('BsdfTransparent',410,480)
        cut = node('MixShader',675,410)
        link(base.outputs['Alpha'],cut.inputs[0])
        link(clear.outputs[0],cut.inputs[1])
        link(mix.outputs[0],cut.inputs[2])
        shaded = cut.outputs[0]
    link(shaded,node('OutputMaterial',930 if is_leaf else 245,400).inputs['Surface'])
    return m


def coords(source):
    value = source[:,[0,2,1]].copy()
    value[:,1] *= -1
    return value


def mount(collection, materials, filename):
    with np.load(filename) as data:
        name,kind = str(data['name']),str(data['mat'])
        pts, ns, uv, shade, tri = [data[k] for k in ('p','n','uv','c','f')]
    print('Loading',name,len(tri),'triangles',flush=True)
    mesh = bpy.data.meshes.new(name)
    mesh.vertices.add(len(pts))
    mesh.vertices.foreach_set('co',coords(pts).ravel())
    mesh.loops.add(tri.size)
    mesh.loops.foreach_set('vertex_index',tri.astype(np.int32,copy=False).ravel())
    mesh.polygons.add(len(tri))
    mesh.polygons.foreach_set('loop_start',np.arange(len(tri),dtype=np.int32)*3)
    mesh.polygons.foreach_set('use_smooth',np.ones(len(tri),dtype=np.bool_))
    mesh.update(calc_edges=True)
    layer = mesh.uv_layers.new(name='UVMap')
    layer.uv.foreach_set('vector',uv[tri.ravel()].ravel())
    ca = mesh.color_attributes.new(name='Pigment',type='FLOAT_COLOR',domain='POINT')
    ca.data.foreach_set('color',np.column_stack((shade,np.ones(len(pts),dtype='f'))).ravel())
    mesh.normals_split_custom_set_from_vertices(coords(ns))
    mesh.materials.append(materials[kind])
    obj = bpy.data.objects.new(name,mesh)
    collection.objects.link(obj)
    return obj


def aim(obj,at):
    obj.rotation_euler = (Vector(at)-obj.location).to_track_quat('-Z','Y').to_euler()


def stage(scene,collection):
    world = scene.world = bpy.data.worlds.new('Open shade')
    world.use_nodes = True
    bg = world.node_tree.nodes.get('Background')
    bg.inputs[0].default_value = (.66,.77,1.,1)
    bg.inputs[1].default_value = .48
    # The distant ground and camera sky converge to a common grey.
    backdrop = (.45,.472,.48,1)
    nt = world.node_tree
    path = nt.nodes.new('ShaderNodeLightPath')
    mix = nt.nodes.new('ShaderNodeMixShader')
    distant = nt.nodes.new('ShaderNodeBackground')
    distant.inputs[0].default_value = backdrop
    path.location = (-470,400)
    distant.location = (-180,-180)
    mix.location = (260,180)
    out = nt.nodes.get('World Output')
    out.location = (540,140)
    nt.links.new(path.outputs['Is Camera Ray'],mix.inputs[0])
    nt.links.new(bg.outputs[0],mix.inputs[1])
    nt.links.new(distant.outputs[0],mix.inputs[2])
    nt.links.new(mix.outputs[0],out.inputs[0])
    def light(name,kind,pos,strength,tone,width):
        light = bpy.data.lights.new(name,kind)
        light.energy, light.color = strength, tone
        if kind == 'SUN':
            light.angle = width
        else:
            light.shape, light.size = 'DISK', width
        obj = bpy.data.objects.new(name,light)
        collection.objects.link(obj)
        obj.location = pos
        aim(obj,(0,0,4))
    light('Afternoon sun','SUN',(-10,-4,12.5),5.1,(1,.87,.67),.065)
    light('Canopy rim','AREA',(4,8,12),4400,(1,.94,.81),6)
    light('Open sky','AREA',(-5,-10,8),1200,(.78,.88,1),9)
    light('Bark rake','AREA',(-4.4,-2.3,2.7),310,(1,.86,.68),2.2)
    m = bpy.data.materials.new('Neutral ground')
    m.use_nodes = True
    surface = m.node_tree.nodes.get('Principled BSDF')
    surface.inputs['Base Color'].default_value = (.31,.31,.292,1)
    surface.inputs['Roughness'].default_value = .91
    nt = m.node_tree
    geo = nt.nodes.new('ShaderNodeNewGeometry')
    geo.location = (-760,370)
    dist = nt.nodes.new('ShaderNodeVectorMath')
    dist.operation = 'LENGTH'
    dist.location = (-550,370)
    nt.links.new(geo.outputs[0],dist.inputs[0])
    fade = nt.nodes.new('ShaderNodeMapRange')
    fade.interpolation_type = 'SMOOTHSTEP'
    fade.location = (-310,390)
    fade.inputs['From Min'].default_value = 2
    fade.inputs['From Max'].default_value = 15
    nt.links.new(dist.outputs['Value'],fade.inputs[0])
    em = nt.nodes.new('ShaderNodeEmission')
    em.location = (110,-175)
    em.inputs[0].default_value = backdrop
    mix = nt.nodes.new('ShaderNodeMixShader')
    mix.location = (355,220)
    out = nt.nodes.get('Material Output')
    out.location = (595,220)
    nt.links.new(fade.outputs[0],mix.inputs[0])
    nt.links.new(surface.outputs[0],mix.inputs[1])
    nt.links.new(em.outputs[0],mix.inputs[2])
    nt.links.new(mix.outputs[0],out.inputs[0])
    mesh = bpy.data.meshes.new('Ground')
    mesh.from_pydata([(-800,-800,0),(800,-800,0),(800,800,0),(-800,800,0)],[],[(0,1,2,3)])
    mesh.materials.append(m)
    floor = bpy.data.objects.new('Shadow floor',mesh)
    collection.objects.link(floor)
    return floor


SHOTS = {
    'field': ((0,-32,2.3),(.32,0,5.42),23.6,16/9,1.8),
    'study': ((0,-32,2.3),(-.36,0,5.37),20.8,1.5,2.2),
    'oak': ((-10,-29,1.7),(-.36,0,5.25),21,1.5,4),
    'grass': ((-2.72,-3.89,1.35),(-.25,0,.76),4.46,16/9,3.5),
    'under': ((-.9,-7,.95),(-.35,0,3.21),8.76,16/9,4.5),
    'acorns': ((-2.77871,-4.41239,3.28186),(-2.65871,-3.83239,3.25186),.163,16/9,22),
    'portrait': ((0,-36,8.5),(-.32,0,5.34),24.1,16/9,0),
    'side': ((-25,-23,8.5),(-.25,0,5.34),24.8,16/9,0),
    'back': ((18,32,9),(-.4,0,5.34),20.4,1.45,0),
    'trunk': ((-.75,-4.35,1.5),(-.21,0,1.46),3.35,1.06,0),
    'bark': ((-.76,-1.68,1.36),(-.27,-.63,1.44),.745,16/9,0),
    'leaves': ((-5.17,-4.32,3.54),(-4.976,-3.588,3.213),.737,16/9,5.6),
    'spray': ((2.05,-6.21,4.74),(2.327,-5.079,4.295),.84,1.46,7),
    'tips': ((-2.12,-4.83,3.57),(-2.776,-3.836,3.18),.49,1.46,8),
    'roots': ((-2.12,-3.22,.92),(-.21,0,.63),3.65,1.55,0),
    'limbs': ((-1.25,-5.9,1.48),(-.6,0,3.04),6.24,1.52,0),
}
FIELD = {'field','study','oak','grass','under','acorns','leaves','spray','tips'}


def camera(collection, tag, shot):
    pos, target, width, ratio, aperture = shot
    cam = bpy.data.cameras.new(tag)
    cam.lens = 36*math.dist(pos,target)/width
    cam.clip_start = .01
    cam.clip_end = 1500
    cam.sensor_fit = 'HORIZONTAL'
    if aperture:
        cam.dof.use_dof = True
        cam.dof.focus_distance = math.dist(pos,target)
        cam.dof.aperture_fstop = aperture
    obj = bpy.data.objects.new(tag,cam)
    collection.objects.link(obj)
    obj.location = pos
    aim(obj,target)
    return obj


def main():
    opt = options()
    if opt.save_only:
        opt.save=True
        opt.shots=[]
    if opt.mode=='refined':
        from coverage_poses import ROOT_SHOTS
        from detail_poses import DETAIL_SHOTS
        from foliage_poses import FOLIAGE_SHOTS
        SHOTS.update(ROOT_SHOTS)
        SHOTS.update(DETAIL_SHOTS)
        SHOTS.update(FOLIAGE_SHOTS)
        FIELD.update(DETAIL_SHOTS)
        FIELD.update(FOLIAGE_SHOTS)
    opt.out = opt.out.resolve()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    cycles(scene,opt.samples)
    asset = bpy.data.collections.new('English Oak')
    studio = bpy.data.collections.new('Studio')
    scene.collection.children.link(asset)
    scene.collection.children.link(studio)
    cache = WORK/opt.mode
    tex = cache if opt.mode=='reference' else opt.out/'textures'
    materials = {k:material(k,tex) for k in ('leaf','bark','twig','moss','acorn')}
    for file in sorted(cache.glob('*.npz')):
        mount(asset,materials,file)
    if len(asset.objects) != (2 if opt.mode=='reference' else 8):
        raise RuntimeError('Run make_oak.py for this mode first')
    scene.name = 'Studio'
    stage(scene,studio)
    cams = {tag:camera(studio,tag,shot) for tag,shot in SHOTS.items() if tag not in FIELD}
    if opt.save or FIELD.intersection(opt.shots):
        from field import terrain,terrain_z,fallen_leaves,sky
        from meadow import meadow
        outdoor = bpy.data.scenes.new('Meadow')
        cycles(outdoor,opt.samples)
        ground = bpy.data.collections.new('Meadow')
        outdoor.collection.children.link(ground)
        outdoor.collection.children.link(asset)
        sky(outdoor,opt.sun,opt.rotation)
        terrain(ground)
        meadow(ground,terrain_z)
        if opt.mode!='reference':
            fallen_leaves(ground,cache,materials['leaf'])
        cams.update({tag:camera(ground,tag,SHOTS[tag]) for tag in sorted(FIELD)})
    dest = (WORK/'previews'/opt.mode if opt.preview else opt.out if opt.flat_output else opt.out/'renders')
    dest.mkdir(exist_ok=True,parents=True)
    def set_shot(tag):
        active = outdoor if tag in FIELD else scene
        active.camera = cams[tag]
        active.render.resolution_x = opt.width
        active.render.resolution_y = round(opt.width/SHOTS[tag][3])
        active.render.filepath = str(dest/(('original' if opt.mode=='reference' else tag)+'.png'))
        bpy.context.window.scene = active
    if opt.save:
        if opt.mode not in ('final','refined'):
            raise ValueError('Only the full specimen is saved')
        set_shot('portrait')
        set_shot('field')
        bpy.ops.file.pack_all()
        for screen in bpy.data.screens:
            for area in screen.areas:
                if area.type=='VIEW_3D':
                    space = area.spaces.active
                    space.region_3d.view_distance = 18
                    space.region_3d.view_location = (0,0,5.4)
                    space.region_3d.view_rotation = cams['field'].rotation_euler.to_quaternion()
                    space.camera = cams['field']
                    space.region_3d.view_perspective = 'CAMERA'
                    space.shading.color_type='MATERIAL'
                    space.overlay.show_overlays = False
        render_root = '//' if opt.flat_output else '//renders/'
        scene.render.filepath = render_root+'portrait.png'
        outdoor.render.filepath = render_root+'field.png'
        bpy.context.preferences.filepaths.save_version = 0
        bpy.ops.wm.save_as_mainfile(filepath=str(opt.out/'English Oak.blend'),compress=True)
    for tag in opt.shots:
        set_shot(tag)
        bpy.ops.render.render(write_still=True)


if __name__=='__main__':
    main()

