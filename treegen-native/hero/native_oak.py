"""Read a full TreeGen specimen via its public C API. Y up, metres, linear tints."""
from pathlib import Path
import ctypes as c
import sys
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'samples'))
from grow import TreeGen, Part


def grow(dll, settings, images=False):
    tg = TreeGen(str(dll))
    recipe, plant = c.c_void_p(), c.c_void_p()
    tg._call("tg_recipe_create", b"English Oak", c.byref(recipe))
    try:
        for k, v in settings.items():
            if isinstance(v, str):
                tg._call("tg_recipe_set_text", recipe, k.encode(), v.encode())
            else:
                tg._call("tg_recipe_set_number", recipe, k.encode(), c.c_double(v))
        tg._call("tg_grow", recipe, c.byref(plant))
        result = []
        for i in range(tg.library.tg_plant_part_count(plant)):
            p = Part(size=c.sizeof(Part))
            tg._call("tg_plant_part", plant, i, c.byref(p))
            def read(ptr, n=3, count=p.vertex_count):
                return np.ctypeslib.as_array(ptr, (count, n)).copy()
            tex = {}
            if images:
                for key in ('colour', 'normal', 'orm'):
                    im = getattr(p, key)
                    if im.width:
                        tex[key] = read(im.texels, 4, im.width*im.height).reshape(im.height, im.width, 4)
            result.append((read(p.positions), read(p.normals), read(p.uvs, 2), read(p.colours),
                           read(p.indices, 3, p.index_count // 3), tex))
        return result
    finally:
        if plant:
            tg.library.tg_plant_destroy(plant)
        tg.library.tg_recipe_destroy(recipe)

