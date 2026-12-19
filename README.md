# English Oak

[Open the gallery](https://samg-coder.github.io/English-Oak/) · [Orbit the tree](https://samg-coder.github.io/English-Oak/orbit/) · [Download the files](https://github.com/SamG-Coder/English-Oak/releases/tag/v1.0.0)

![English Oak in the meadow](docs/images/field.jpg)

This is a single procedural English Oak grown with [TreeGen Native](https://github.com/SamG-Coder/treegen-native/tree/bd580c71343e392be4e3b0e17b71cc99918298d3), seed **5221**. It stands 11.44 m tall and spans 15.73 × 17.00 m. The asset has 189,731 folded leaves, 88 acorns, 26 scaffold limbs and 14 root groups.

## Get the model

| Download | Contents |
| --- | --- |
| [Blender scene](https://github.com/SamG-Coder/English-Oak/releases/download/v1.0.0/English-Oak.blend) | Meadow, Studio and Inspection, with six packed maps and an editable camera rig. Built with Blender 5.2.1 LTS. |
| [Tree only, GLB](https://github.com/SamG-Coder/English-Oak/releases/download/v1.0.0/English-Oak.glb) | Eight meshes, vertex colours, tangents, embedded PBR maps and double-sided masked leaves. |
| [Texture sources](https://github.com/SamG-Coder/English-Oak/releases/download/v1.0.0/Oak-Textures.zip) | 4K bark maps including the 16-bit source height field, plus a 2K leaf atlas with four variants. |
| [Meadow, 3840 × 2160](https://github.com/SamG-Coder/English-Oak/releases/download/v1.0.0/field.png) | A direct Cycles render. |

Open **Inspection** in the Blender scene and change the frame to switch cameras. The [frame list](docs/orbit/frames.csv) identifies each view. Append the English Oak collection to reuse the tree. Use Cycles to see the transparent leaf edges and transmission.

## What the survey shows

The [81 views](https://samg-coder.github.io/English-Oak/orbit/) are synthetic Cycles captures of the inspection build, under fixed lights with depth of field disabled. They cover 24 ground-level directions, 16 elevated views, eight crown views, a vertical view, 12 root views, 12 fork views and eight upward views. Each ring has a JSON file in [docs/orbit](docs/orbit) with lens, camera-to-world transform and resolution. The gallery uses JPEG previews and links to the 4K originals in the release.

The survey highlighted a flattened root, discontinuous bark at side-root joints, a notched branch shoulder and heavy taper on several descending forks. The downloadable model includes the subsequent corrections and remapped wood caps. Its Inspection scene reproduces the camera positions on the revised meshes. The [topology report](Oak/Final/topology.json) covers 5,906,088 vertices and 7,128,726 triangles. Some wood normals still oppose geometric faces around buried roots and overlapping collars. The tree uses overlapping shells and masked leaves, with no low-poly LODs or wind rig.

## Project contents

- [Rebuild the asset and the survey](BUILD.md) using the included native C++ source, [recipe](treegen-native/hero/english_oak.json), Python generators and Blender scripts.
- [Read the botanical comparison](Oak/reference/measurements.md) and [final measurements](Oak/Final/measurements.json). The real oak photographs, botanical descriptions and scientific papers are linked at their sources. The [Wollaton Park photograph](https://friendsofwollatonpark.org.uk/wp-content/uploads/2023/05/IMG_2697-1200x900.jpeg) guided the crown silhouette.
- [Earlier renders](Oak/renders) show the stock preset and the first detailed build. The [early meadow](Oak/reference/cycles-study.png), [ImageGen edit](Oak/reference/imagegen-study.png) and [prompt](Oak/reference/prompt.txt) document the visual study. The generated image was used for art direction only. The build generates its own geometry and textures.
- The native library is included under its [MIT license](treegen-native/LICENSE). External photographs and papers remain with their respective rights holders.


## Follow the corrections

Open the [matched 4K review](https://samg-coder.github.io/English-Oak/review/) for four before-and-after comparisons and ten additional views of the final tree. The [review notes](Oak/Final/README.md) explain the image names and mesh checks. The [early inspection archive](https://github.com/SamG-Coder/English-Oak/releases/download/v1.0.0/Inspection-Before.zip) contains the preflight views and the earlier meadow render.

Two archived builds preserve the earlier geometry. [Study-1440p.zip](https://github.com/SamG-Coder/English-Oak/releases/download/v1.0.0/Study-1440p.zip) contains the initial Blender scene, GLB, maps, renders and offline gallery. [Survey-Models.zip](https://github.com/SamG-Coder/English-Oak/releases/download/v1.0.0/Survey-Models.zip) contains the pre-correction 4K scene and GLB, capture metadata, previews and an offline viewer. Extract it into a scan subfolder of the study, then add the 81 survey PNGs there for full resolution. The file SHA256SUMS.txt in that archive applies to the survey versions only.

To collect the survey PNGs with GitHub CLI, run this command from the extracted study directory.

```powershell
gh release download v1.0.0 --repo SamG-Coder/English-Oak --dir scan --pattern 'eye_*.png' --pattern 'high_*.png' --pattern 'crown_*.png' --pattern 'zenith_*.png' --pattern 'up_*.png' --pattern 'roots_*.png' --pattern 'forks_*.png'
```
