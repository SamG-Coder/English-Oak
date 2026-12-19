"""Oblique studio coverage of the exposed English Oak root fans, in Blender metres."""

# Camera position, aim point, frame width at the aim point, aspect and aperture.
# The offset targets center the projected root footprint, including the long
# root toward +X, +Y. The last camera sits below the low overhanging branches.
ROOT_SHOTS = {
    'footprint_00': (( 2.96, -3.65, 3.60), ( .59,  .00, .16), 5.11, 16/9, 0),
    'footprint_01': (( 3.70,  2.89, 3.25), (1.02,  .92, .16), 6.42, 16/9, 0),
    'footprint_02': ((-2.76,  3.80, 3.10), ( .06,  .56, .16), 5.33, 16/9, 0),
    'footprint_03': ((-2.06, -2.83, 2.50), (-.13, -.33, .16), 5.61, 16/9, 0),
}
