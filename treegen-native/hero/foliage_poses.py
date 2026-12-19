"""Meadow detail cameras for English Oak seed 5221, in Blender Z-up metres.

The two views target separate outer shoots. Each tuple specifies camera
position, aim point, horizontal field width at focus, aspect and f-stop.
"""

FOLIAGE_SHOTS = {
    # Blade 73105 at the top of the crown, looking down on its upper face.
    'sunny': ((3.630556, 2.243453, 11.196508), (3.897229, 2.319289, 10.744806),
              .322, 16/9, 16),
    # Blade 22727 from below. A clear path to the sun lights the far face.
    'underside': ((-.002548, -5.553735, 6.507902), (-.202923, -5.632607, 6.992184),
                  .326, 16/9, 14),
}
