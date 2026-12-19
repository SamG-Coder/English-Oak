# English Oak inspection notes

[Explore the survey](https://samg-coder.github.io/English-Oak/orbit/) · [Compare the revisions](https://samg-coder.github.io/English-Oak/review/) · [Download the original images](https://github.com/SamG-Coder/English-Oak/releases/tag/v1.0.0)

The inspection uses a stationary tree and a moving virtual camera. The 81 survey images cover seven sets of camera positions. The inspection lights and focus settings stay fixed to make changes easier to spot. The images are synthetic and do not contain measurements from a physical scan.

## What changed

| Views | Detail to inspect |
| --- | --- |
| forks_06, forks_09 | Shoulder transitions around the branch crotch, a heavy return near the tip of the lower fork and the collar on a lateral limb. |
| roots_10, roots_11 | A flattened root and discontinuities in the bark where secondary roots split off. Three junctions share surface information with their parent roots. |
| footprint_00 through footprint_03 | Four additional views of the root flare from above the ground plane. |
| moss, knot, sunny, underside, acorns | Surface detail, the underside of the canopy, light through the foliage and fruit placement in the meadow. |

The original survey uses filenames such as forks_06.png. Its counterpart after refinement is final-forks_06.png. The final meadow image is field.png. All 14 revised frames are 3840 × 2160. The survey and studio details use up to 12 samples per pixel, the five meadow details use 24 and the wide meadow uses 64. The renderer uses denoising.

## Visible differences

In the matched frames, the lower fork is slimmer and the side shoots are easier to distinguish. A small V remains at the returning twig in forks_06. The collar is broader in forks_09, with a change of grain direction still visible at the junction. The smaller root in roots_10 carries the parent grain further down the curve. In roots_11 there is a tight curl and a crease where the side root meets the larger root. The flat studio floor intersects the buried ends of the roots.

## Mesh checks

The [topology report](topology.json) counts 7,128,726 triangles, with no degenerate faces, unused vertices, zero normals or collapsed UVs. Remapping the end caps gave them texture area. The audit still flags 26,911 triangles with opposing normals, including 5,788 above ground. Together the flagged faces account for about 3.48 m² of the 2,736.58 m² of triangle surface. Intersecting branches and roots remain separate shells. Camera coverage cannot expose every occluded surface.

The [measurements](measurements.json) describe the actual generated tree. The [recipe and mesh counts](specimen.json) identify its inputs. The Blender file has the same inspection camera positions on the refined tree, so individual views can be rendered again.

