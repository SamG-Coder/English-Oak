"""Reopen either delivery in a fresh Blender process. No render or save.

blender -b --factory-startup --python-exit-code 1 -P hero/verify.py -- "../Oak/English Oak.blend"
blender -b --factory-startup --python-exit-code 1 -P hero/verify.py -- "../Oak/English Oak.glb"
"""
import json
import math
from pathlib import Path
import sys

import bpy
import numpy as np


def check(ok, message):
    if not ok:
        raise ValueError(message)


def connected_nodes(tree, output_type):
    """Ignore disconnected shader nodes, for example a sky bypassed by a flat colour."""
    todo = [n for n in tree.nodes if n.type == output_type and n.is_active_output]
    seen = set()
    while todo:
        node = todo.pop()
        if node in seen:
            continue
        seen.add(node)
        yield node
        todo.extend(link.from_node for socket in node.inputs for link in socket.links)


def check_materials(objects):
    images = set()
    for obj in objects:
        mat = obj.active_material
        check(mat and mat.node_tree, f'{obj.name} has no shader')
        nodes = list(connected_nodes(mat.node_tree, 'OUTPUT_MATERIAL'))
        check(any(n.type == 'BSDF_PRINCIPLED' for n in nodes), f'{mat.name} has no linked surface')
        if obj.name not in {'Moss tufts', 'Acorns'}:
            textures = {n.image for n in nodes if n.type == 'TEX_IMAGE'}
            check(len(textures) >= 3 and None not in textures, f'{mat.name} is missing maps')
            images.update(textures)
    for im in images:
        check(im.packed_file and im.packed_file.size > 0, f'{im.name} is not packed')
    sizes = sorted(tuple(im.size) for im in images)
    check(sizes == [(2048, 2048)]*3 + [(4096, 4096)]*3, f'Unexpected texture sizes {sizes}')
    return len(images)


def check_meadow(scene):
    nodes = list(connected_nodes(scene.world.node_tree, 'OUTPUT_WORLD'))
    check(any(n.type == 'BACKGROUND' and n.inputs['Strength'].default_value > 0 for n in nodes),
          'The meadow world has no active light')
    sky = next((n for n in nodes if n.type == 'TEX_SKY' and not n.mute), None)
    check(sky and sky.sun_disc and sky.sun_elevation > 0 and sky.sun_intensity > 0,
          'The meadow sun is missing or disabled')
    groups = {obj.name: obj for obj in scene.objects if obj.modifiers.get('Grow meadow')}
    check({'Fine fescue', 'Summer grass'}.issubset(groups), 'Missing grass scatter')
    counts = dict.fromkeys(groups, 0)
    for instance in bpy.context.evaluated_depsgraph_get().object_instances:
        if not instance.is_instance or not instance.parent or instance.parent.name not in groups:
            continue
        name = instance.parent.name
        m = instance.matrix_world
        check(np.isfinite(m).all() and m.determinant() > 0, f'{name} contains invalid transforms')
        check(len(instance.object.data.polygons) > 0, f'{name} contains empty instances')
        counts[name] += 1
    for name, obj in groups.items():
        check(counts[name] == len(obj.data.vertices) > 0 and not obj.hide_render
              and obj.modifiers['Grow meadow'].show_render, f'{name} lost instances or render visibility')
    return {'sun_degrees': round(math.degrees(sky.sun_elevation), 2), 'instances': counts}


def check_scenes(objects, report):
    views = {}
    for name in ('Studio', 'Meadow'):
        scene = bpy.data.scenes[name]
        bpy.context.window.scene = scene
        bpy.context.view_layer.update()
        check(scene.render.engine == 'CYCLES', f'{name} is not using Cycles')
        check(all(scene.objects.get(o.name) == o and o.visible_get() and not o.hide_render
                  for o in objects), f'{name} is missing shared oak parts')
        if name == 'Meadow':
            report.update(check_meadow(scene))
        else:
            check(any(o.type == 'LIGHT' and o.data.type == 'SUN' and o.data.energy > 0
                      and not o.hide_render for o in scene.objects), 'Missing studio sun')
        cameras = [o for o in scene.objects if o.type == 'CAMERA']
        check(scene.camera in cameras, f'{name} has no active camera')
        for o in cameras:
            check(np.isfinite(o.matrix_world).all() and o.matrix_world.determinant() > 0
                  and o.data.lens > 0 and 0 < o.data.clip_start < o.data.clip_end,
                  f'Invalid camera {o.name}')
        cam = scene.camera
        r = scene.render
        projection = cam.calc_matrix_camera(bpy.context.evaluated_depsgraph_get(),
                                             x=r.resolution_x, y=r.resolution_y,
                                             scale_x=r.pixel_aspect_x, scale_y=r.pixel_aspect_y)
        views[name] = np.array(projection @ cam.matrix_world.inverted(), dtype='f')
    return views


def read(collection, key, size):
    values = np.empty((len(collection), size), dtype='f')
    collection.foreach_get(key, values.ravel())
    check(values.size and np.isfinite(values).all(), f'Empty or invalid {key} array')
    return values


def check_meshes(objects, expected, views):
    low, high = np.full(3, np.inf), np.full(3, -np.inf)
    nv = nt = 0
    for obj in objects:
        mesh = obj.data
        check(len(mesh.loops) == len(mesh.polygons)*3, f'Expected triangles on {obj.name}')
        nv += len(mesh.vertices)
        nt += len(mesh.polygons)
        check(mesh.uv_layers and mesh.color_attributes, f'Missing UVs or colours on {obj.name}')
        read(mesh.uv_layers.active.uv, 'vector', 2)
        read(mesh.color_attributes[0].data, 'color', 4)
        p = read(mesh.vertices, 'co', 3)
        world = np.asarray(obj.matrix_world, dtype='f')
        p = np.einsum('ij,kj->ki', world[:3, :3], p) + world[:3, 3]
        # Both formats open Z-up in Blender. TreeGen's coordinates are (X, Z, -Y).
        for name, view in views.items():
            clip = np.einsum('ij,kj->ki', view[:, :3], p) + view[:, 3]
            check((np.abs(clip[:, :3]) <= clip[:, 3:4]).all(), f'{name} camera crops {obj.name}')
        p[:, 1] *= -1
        low = np.minimum(low, p.min(axis=0)[[0, 2, 1]])
        high = np.maximum(high, p.max(axis=0)[[0, 2, 1]])
    check((nv, nt) == (expected['vertices'], expected['triangles']), f'Count mismatch {(nv, nt)}')
    bounds = np.stack((low, high))
    check(np.allclose(bounds, expected['bounds_m_y_up'], atol=1e-5, rtol=0), f'Bounds mismatch {bounds}')
    return {'vertices': nv, 'triangles': nt, 'bounds_m_y_up': bounds.round(5).tolist()}


def verify(path):
    expected = json.loads(path.with_name('specimen.json').read_text())
    report = {'asset': path.name}
    if path.suffix.lower() == '.blend':
        bpy.ops.wm.open_mainfile(filepath=str(path), load_ui=False, use_scripts=False)
        objects = list(bpy.data.collections['English Oak'].all_objects)
        views = check_scenes(objects, report)
    elif path.suffix.lower() == '.glb':
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.import_scene.gltf(filepath=str(path), merge_vertices=False, import_pack_images=True)
        bpy.context.view_layer.update()
        objects = list(bpy.context.scene.objects)
        views = {}
    else:
        raise ValueError('Pass an English Oak .blend or .glb path after --')
    check(len(objects) == 8 and all(o.type == 'MESH' for o in objects), 'Expected eight oak meshes')
    report['meshes'] = len(objects)
    report['packed_images'] = check_materials(objects)
    report.update(check_meshes(objects, expected, views))
    print('Verified', json.dumps(report), flush=True)


if __name__ == '__main__':
    verify(Path(sys.argv[sys.argv.index('--') + 1]).resolve())
