# English Oak

This example takes one TreeGen Native English Oak through a high-detail build. It uses the public C API and the Python sample bindings. The native catalog and library defaults stay unchanged. The process is specific to the oak at seed 5221 and its native ring layout.

The [recipe](english_oak.json) uses the old habit. The comparison uses the stock English Oak with the same seed and the same studio camera. Both the recipe and the subsequent detailing contribute to the difference.

## Rebuild on Windows

From the repository root, use PowerShell, CMake, the Visual Studio C++ toolchain and Blender 5.2. The Python bundled with this Blender installation includes NumPy and OpenImageIO. The BlenderCLI build can also render the cached meshes. The commands below use the local installations on D. Change the three paths if needed.

The build writes caches in `build/oak` and replaces the generated assets, renders and data in the sibling directory `../Oak`. Save any hand edits to the delivered scene under a separate name first. Allow several GB of scratch disk space. The gallery and the reference study are separate documentation.

```powershell
$python = 'D:\Blender\5.2\python\bin\python.exe'
$blender = 'D:\Blender\blender.exe'
$cli = 'D:\BlenderCLR\install\blender.exe'

cmake -S . -B build
cmake --build build --config Release -- /m:1 /nr:false
ctest --test-dir build -C Release --output-on-failure
$env:PATH = (Resolve-Path build/Release).Path + ';' + $env:PATH
& build/pbr/Release/test_pbr.exe

& $python hero/bark.py ../Oak/textures
& $python hero/leaf_atlas.py ../Oak/textures
& $python hero/make_oak.py --reference
& $python hero/measure.py ../Oak | Set-Content -Encoding utf8 ../Oak/measurements.json

& $blender -b --factory-startup --python-exit-code 1 -P hero/studio.py -- --save --width 2560 --samples 72 --shots field grass acorns
& $cli hero/studio.py --width 2560 --samples 56 --shots leaves under portrait bark side
& $cli hero/studio.py --mode reference --width 2560 --samples 56 --shots portrait
& $cli hero/studio.py --width 3000 --samples 64 --shots study

& $blender -b --factory-startup --python-exit-code 1 -P hero/verify.py -- '../Oak/English Oak.blend'
& $blender -b --factory-startup --python-exit-code 1 -P hero/verify.py -- '../Oak/English Oak.glb'
```

Standard Blender can render any of the CLI shots. Replace `& $cli hero/studio.py` with `& $blender -b --factory-startup --python-exit-code 1 -P hero/studio.py --` and keep the remaining arguments. The renderer selects a supported GPU when available. Sample counts are upper bounds with adaptive sampling. Device, Blender version and denoiser can affect the rendered pixels.

For a faster iteration after generating the textures, run the following. Preview renders stay under `build/oak/previews`.

```powershell
& $python hero/make_oak.py --draft
& $cli hero/studio.py --mode draft --preview --width 1280 --samples 12 --shots field grass acorns
```

## Editing the asset

- Open **Meadow** for the outdoor camera. The world node named **Sky Texture** controls sun elevation and rotation. The build also accepts `--sun` and `--rotation` in degrees. The defaults are 32 and 238. Cloud noise and camera-ray tint shape the visible sky.
- **Studio** shows the same eight objects with a neutral floor and separate lights. Append the **English Oak** collection alone to use the tree elsewhere. The two scenes share their tree meshes and materials.
- The saved cameras **field**, **grass**, **under**, **leaves**, **acorns**, **portrait**, **bark** and **side** use 2560 × 1440. **study** uses 3000 × 2000. Change the output size when changing aspect ratio. Solid viewport shading shows the underlying leaf geometry. Use Cycles for cutouts, translucent foliage and shadows.
- The stand-alone GLB uses metres and Y up. Its PBR materials use masked, double-sided leaves, tangents, vertex tints and embedded maps. The Blender shaders add a thin-leaf transmission component and procedural fruit variation. The GLB omits the landscape and cameras.
- The scene is designed for rendering and inspection. It has over six million tree triangles, overlapping limb shells, alpha-masked foliage and fine moss triangles. The root bottoms extend below ground level. It has no wind rig or reduced-detail meshes.

## How it works

| Source | Responsibility |
| --- | --- |
| [native_oak.py](native_oak.py), [make_oak.py](make_oak.py) | Grow the preset through the DLL, copy native buffers, cache meshes and package the tree. |
| [sculpt.py](sculpt.py), [bark.py](bark.py) | Resample native growth rings, sculpt buttresses and weathered grain, and generate 4096² bark maps. The 16-bit height map drives geometry during the build. |
| [canopy.py](canopy.py), [leaf_atlas.py](leaf_atlas.py) | Add lateral and terminal shoots. Fold individually oriented leaves and shade four veined variations in a 2048² atlas. |
| [moss.py](moss.py), [acorns.py](acorns.py) | Sample moss on the wood surface and attach modeled fruit clusters to the twig axes. |
| [field.py](field.py), [meadow.py](meadow.py), [studio.py](studio.py) | Build the sky, terrain, scattered ground cover and both Cycles scenes. |
| [oak_glb.py](oak_glb.py), [measure.py](measure.py), [verify.py](verify.py) | Write and read back the GLB, measure actual geometry and coverage, then check both deliveries in fresh Blender processes. |

The photographic references and the separate ImageGen study informed visual choices. None are inputs to the build. Changing the recipe can move the tips in the macro cameras. Changing the native ring resolution or species requires revisiting the ring classification in `sculpt.py`.

