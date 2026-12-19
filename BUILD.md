# Rebuilding English Oak

The included TreeGen Native snapshot and the oak-specific scripts are self-contained. The commands below use PowerShell 7 on Windows, Visual Studio with C++ support, CMake, Blender 5.2.1 LTS with its bundled NumPy and OpenImageIO, and FFmpeg for JPEG proofs. Set the Blender paths for your installation. Use a fresh checkout because the scripts overwrite generated files. Allow several GB of working space.

## Build and generate the maps

```powershell
Set-Location treegen-native
$python = 'D:\Blender\5.2\python\bin\python.exe'
$blender = 'D:\Blender\blender.exe'
cmake -S . -B build
cmake --build build --config Release
$env:PATH = (Resolve-Path build/Release).Path + ';' + $env:PATH
ctest --test-dir build -C Release --output-on-failure
& $python hero/bark.py ../Oak/textures
& $python hero/leaf_atlas.py ../Oak/textures
foreach ($folder in '../Oak/scan','../Oak/Final') {
    New-Item -ItemType Directory -Path "$folder/textures" -Force | Out-Null
    Copy-Item ../Oak/textures/* "$folder/textures/"
}
```

## Make the downloadable model

```powershell
& $python hero/make_oak.py --refined --out ../Oak/Final
& $python hero/measure.py ../Oak/Final --mode refined | Set-Content ../Oak/Final/measurements.json -Encoding utf8
& $python hero/audit_topology.py build/oak/refined | Set-Content ../Oak/Final/topology.json -Encoding utf8
& $blender -b --factory-startup --python-exit-code 1 -P hero/studio.py -- --mode refined --save-only --flat-output --out ../Oak/Final --width 3840 --samples 64
$scene = '../Oak/Final/English Oak.blend'
& $blender -b --factory-startup $scene --python-exit-code 1 -P hero/inspection.py
& $blender -b --factory-startup $scene --python-exit-code 1 -P hero/review.py
```

The local filenames contain a space where the release filenames use a hyphen. Run the inspection installer once per freshly saved scene. The last command renders 14 final views. To render just the meadow, append `-- field` to that command.

## Reproduce the survey before the last corrections

```powershell
& $python hero/make_oak.py --reference --out ../Oak/scan
& $python hero/measure.py ../Oak/scan | Set-Content ../Oak/scan/measurements.json -Encoding utf8
& $blender -b --factory-startup --python-exit-code 1 -P hero/studio.py -- --save --flat-output --out ../Oak/scan --width 3840 --samples 64 --shots field
$scene = '../Oak/scan/English Oak.blend'
& $blender -b --factory-startup $scene --python-exit-code 1 -P hero/inspection.py
& $blender -b --factory-startup $scene --python-exit-code 1 -P hero/sweep.py -- ../Oak/scan --resume
& ./hero/proofs.ps1
& $python hero/check_framing.py ../Oak/scan
& $python hero/audit_scan.py ../Oak/scan
& $blender -b --factory-startup $scene --python-exit-code 1 -P hero/inspection.py -- --check
```

For a new survey of the revised geometry, give sweep.py the Final scene and a fresh output directory. The resume option skips complete PNGs. The [original 1440p workflow](treegen-native/hero/README.md) describes the earlier study. Start its commands inside treegen-native. Later improvements to the scripts can change the appearance of earlier studies. The original stills are archived in [Oak/renders](Oak/renders).

