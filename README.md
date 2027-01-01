# Phone Switcher for GTA V

Choose a phone for each GTA V Enhanced protagonist and a shared style for background characters. The Story Mode menu previews the model while you browse.

**Development preview · Windows x64 · Enhanced Story Mode**

**[Download Phone Switcher v0.1.0 for Windows x64](https://github.com/beskaignacy-cell/PhoneSwitcher/releases/download/v0.1.0/PhoneSwitcher-v0.1.0-win64.zip)** · [Release notes](https://github.com/beskaignacy-cell/PhoneSwitcher/releases/tag/v0.1.0) · [Installation / Instalacja](INSTALL.txt) · [Mirror](https://github.com/beskaignacy-cell/PhoneSwitcher/raw/refs/heads/main/downloads/PhoneSwitcher-v0.1.0-win64.zip)

Download **PhoneSwitcher-v0.1.0-win64.zip** under Assets. This package includes the compiled menu and a setup tool. Offline menu, installation and restore tests passed. In-game testing is pending.

### Windows ZIP

You need a working Enhanced Story Mode profile with ASI support, Script Hook V, a mods-folder loader and an editable OPEN `mods/x64c.rpf` with the original phones and an OPEN `lev_des.rpf`. Setup uses Python 3.11+, PowerShell and your own Enhanced-compatible CodeWalker.

1. Exit GTA V. Extract the whole ZIP outside the game. Keep this folder and its backup.
2. Run `PhoneSwitcher.cmd`, select **1**, then enter the folder containing `mods` and your CodeWalker directory.
3. Open Story Mode, press **F7**, choose phones and save with **Enter**.
4. **Exit GTA V and run option 1 again after every change**, then start Story Mode. Option **2** restores the previous files.

If a launcher already manages Phone Switcher, keep that integration and skip standalone setup. Use a separate, unmodified game profile for GTA Online.

| Michael | Franklin | Trevor | Other characters |
|:---:|:---:|:---:|:---:|
| <img src="assets/previews/burgundy18pro.png" width="104" alt="Burgundy phone"> | <img src="assets/previews/orange17pro.png" width="104" alt="Orange phone"> | <img src="assets/previews/black17.png" width="104" alt="Black phone"> | <img src="assets/previews/pink15.png" width="104" alt="Pink phone"> |
| iPhone 18 Pro | iPhone 17 Pro | iPhone 17 | iPhone 15 |
| Burgundy | Orange | Black | Pink |

These are the defaults. Every row can use any phone, including the same phone as another character. Renders show the custom models. Background characters share several game props, so some scenes may reuse the same phone.

## Controls

<img src="assets/menu.png" width="650" alt="Phone Switcher menu with Franklin selected and an orange phone preview">

*Offline preview drawn from the menu code. Font rendering and scale may differ in GTA V.*

| Key | Action |
| --- | --- |
| F7 | Open the menu or close it and discard unsaved edits |
| Up / Down | Select a character |
| Left / Right | Cycle through models |
| Enter | Save all four choices |
| R | Preview the defaults. Press Enter to save them |
| Esc / Backspace | Discard unsaved edits and close |

With the game closed, edit `PhoneSwitcher/settings.ini` in the standalone profile or `runtime/settings.ini` in the launcher-managed profile. Choose an unused key from A–Z except R, or F1–F12. Set `Language=EN` or `Language=PL`. The default is Polish.

The menu changes the appearance of phone props. It leaves the calling interface, mission scripts and game saves alone. Saving writes a small file. Launcher integrations can apply that file automatically at the next launch. The ZIP uses the manual apply step above.

## Build a development profile

The following steps are for developers building a launcher integration from source. To reproduce the standalone ZIP instead, finish step 2, install the Python packages in `tools/models/requirements.txt` and run `python tools/package.py --asi build/PhoneSwitcher.asi --output PhoneSwitcher-v0.1.0-win64.zip`. Packaging reads only the compiled plugin, authored assets and source files.

1. Supply Zig 0.14.1, the Script Hook V SDK, Python 3.11, PowerShell 7.3 or newer and an Enhanced-compatible CodeWalker installation. The target profile needs a compatible ASI loader, Script Hook V and a working mods-folder loader.
2. Run `./build.ps1 -Sdk $sdk -Zig $zig` from PowerShell. Use the root of your SDK and the path to Zig. The build tests the menu with simulated inputs and creates `build/PhoneSwitcher.asi`.
3. Follow the [model build guide](tools/models/README.md) to create the local YDR variants. Supply your own exported templates and an existing, editable OPEN copy of `mods/x64c.rpf` with the original 13 slots. Both the outer archive and the nested `lev_des.rpf` must be OPEN.
4. Stage a new private profile on the same NTFS volume as the game. Keep space for two working copies of the archive during rebuilds.

```powershell
$archive = Read-Host "Existing story profile mods/x64c.rpf"
$variants = Read-Host "Generated variants directory"
$cw = Read-Host "Trusted CodeWalker directory"
$private = Read-Host "New private profile outside this repository"
$shell = (Get-Command pwsh.exe).Source
py -3.11 -I tools/stage.py --archive $archive --asi build/PhoneSwitcher.asi --codewalker $cw --variants $variants --shell $shell --output $private
py -3.11 -I tests/profile_test.py $private $archive
```

The staging tool writes only to a new directory. The test uses a disposable game folder and the newly staged profile. Run it before connecting the profile to a launcher. It tests reassignment, cache reuse, rejected input and recovery from four interrupted moves. Launching GTA is a separate manual test.

### Launcher integration

Use [the adapter](tools/profile.py) from a single-instance Story Mode launcher that already manages the game's mods directory. Keep the game closed while preparing or restoring files. The adapter expects absolute paths.

```python
from pathlib import Path
import runpy

# private, game, profile_root and session are absolute pathlib.Path objects.
Profile = runpy.run_path(str(private / "profile.py"))["Profile"]
phones = Profile(private)
phones.prepare(profile_root / "mods" / "x64c.rpf")
# Journal the session first, then move the profile's mods folder into the game.
try:
    phones.mount(game, session)
    phones.check(game, session)
    # Start Story Mode through the host launcher and wait until the game exits.
finally:
    # Only after the game has stopped, before returning mods to profile_root.
    phones.unmount(game, session)
```

Use a new empty session directory each time. If the launcher crashes, run `unmount` with that same session before restoring the rest of the profile. Keep clean launches outside this flow. The ASI on its own can save assignments, but the adapter is what applies them to the models.

## Adding more phones

Give each design a stable lowercase ID. Add its geometry and materials to the [model generator](tools/models), then register it in [catalog.ini](config/catalog.ini). Add a transparent 1:2 PNG named after the ID under `assets/previews`. [The Blender script](tools/preview.py) renders these from verified XML exports. Update the catalog count, extend test coverage and build all 13 variants for each new style. Keep existing IDs stable so older selections continue to work.

The current catalog has four designs. Samsung and Xiaomi models are planned for later updates.

## Before a stable release

- Check the in-game menu at multiple resolutions and verify the binding alongside other installed mods.
- Exercise all three protagonists, background characters, calls, character switches, distant models and cutscenes in Story Mode. Restart after saving and check that the choices persist.
- Review branding, credits and licensing before release. Keep all game exports, local configuration, archives, SDK files and third-party binaries out of the repository.

This is an independent fan project. Product names identify the designs. The game and phone brands are the property of their respective owners.
