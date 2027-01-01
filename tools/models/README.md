# Building PhoneSwitcher models

Use this offline tool to produce all 52 Enhanced YDRs for your local build. The scripts use an existing set of XML exports and write to a separate build directory. They leave the game installation untouched.

## Inputs

Use Python 3.11, PowerShell 7.3 or newer, and a local CodeWalker build with Enhanced support. The tested build was CodeWalker 30 dev48. Keep your exports and build directory outside the repository.

Export these drawables from your original Enhanced installation using CodeWalker. Keep each file named `<name>.ydr.xml` in the same directory.

| Group | Drawable names |
| --- | --- |
| Michael | `prop_phone_ing`, `prop_player_phone_01` |
| Trevor | `prop_phone_ing_02`, `prop_phone_ing_02_lod` |
| Franklin | `prop_phone_ing_03`, `prop_phone_ing_03_lod`, `prop_phone_cs_frank` |
| Shared props | `prop_npc_phone`, `prop_npc_phone_02`, `prop_amb_phone`, `p_amb_phone_01`, `p_cs_cam_phone`, `prop_player_phone_02` |

Keep the exported `prop_phone_cs_frank.ydr/script_rt_npcphone.dds` beside its XML file. The cutscene uses this embedded script target. The remaining textures are generated locally or supplied at runtime by the game.

## Build and verify

Run these commands from this directory in PowerShell. Set each path to match your local setup. Choose an empty output directory for a new build.

```powershell
$raw = Read-Host "Directory containing the 13 XML files"
$build = Read-Host "Private build directory"
$cw = Read-Host "Directory containing CodeWalker.Core.dll"
py -3.11 -m venv "$build\venv"
$python = "$build\venv\Scripts\python.exe"
& $python -m pip install -r requirements.txt
& $python -B build.py --templates $raw --build-dir $build
pwsh -NoProfile -File ./compile.ps1 -CodeWalker $cw -BuildDir $build
& $python -B verify.py --templates $raw --build-dir $build
```

The `variants` directory contains one subdirectory per style. Each has 13 YDRs. `compile.ps1` reloads the compiled bytes and validates the texture data. `verify.py` compares the re-exported geometry, drawables, materials, UVs and screen anchors to the expected values. Check the visuals and live calls separately in Story Mode before releasing changes.

## Adding models

`build.py` maps stable style IDs to designs and defines each slot's display and position. `mesh.py` builds the phone in millimetres, including the simplified distant mesh. `materials.py` creates the texture atlas and static wallpaper. When adding a design, implement both mesh detail levels, update the palette and register the same ID in the menu and model selection logic.

Keep generated XML, textures, compiled drawables and third-party binaries private. These are local build outputs and dependencies.
