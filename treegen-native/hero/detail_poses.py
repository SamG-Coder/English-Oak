"""Fixed-focus Meadow detail views for English Oak seed 5221.

Blender Z up, metres. Each tuple gives camera, target, horizontal coverage
at the target, aspect and aperture. Zero disables defocus in studio.camera
so the surface stays sharp from the edges of a fissure to its floor.
"""

DETAIL_SHOTS = {
    # Front-left root shoulder in broken sunlight, 80 mm equivalent.
    'moss': ((-1.274, -1.176, .670), (-1.0022, -.68218, .38526), .285, 16/9, 0),
    # Large west-facing wound, with the deep recess left of centre.
    'knot': ((-1.850, .698, 1.600), (-.631, .035, 1.768), .704, 16/9, 0),
}
