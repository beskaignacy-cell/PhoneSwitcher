"""Interactive setup for the Windows ZIP. Uses only Python's standard library."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
PRIVATE = ROOT / "private"
STATE = PRIVATE / "backup" / "state.json"
PREFS = PRIVATE / "paths.json"
VARIANTS = PRIVATE / "variants"
sys.path.insert(0, str(ROOT / "installer"))
sys.path.insert(0, str(ROOT / "tools" / "models"))
import Apply
import build


def directory(prompt, default=""):
    display = f" [{default}]" if default else ""
    text = input(prompt + display + "\n> ").strip().strip('"') or default
    if not text:
        raise ValueError("A directory is required.")
    path = Apply.plain(Path(text).absolute())
    Apply.require(path.is_dir(), f"Directory missing: {path}")
    return path


def run_ps(shell, script, *args):
    command = [shell, "-NoProfile", "-NonInteractive"]
    if shell.name.lower() == "powershell.exe":
        command.extend(["-ExecutionPolicy", "RemoteSigned"])
    subprocess.run([*command, "-File", ROOT / script, *args], check=True, timeout=300)


def compile_phones(source, shell, cw):
    print("Preparing phone models from your own mod archive...", flush=True)
    art = ROOT / "designs"
    meshes = json.loads((art / "meshes.json").read_bytes())
    with tempfile.TemporaryDirectory(dir=PRIVATE) as folder:
        stage = Path(folder)
        raw = stage / "templates"
        run_ps(shell, "installer/Export-Templates.ps1", "-Archive", source,
               "-CodeWalker", cw, "-Destination", raw)
        library = build.source(raw, "prop_npc_phone").find("ShaderGroup/Shaders")
        for label, style in build.STYLES.items():
            dest = stage / "gen" / label
            for name, slot in build.SLOTS.items():
                shape = "lod" if name.endswith("_lod") else f"{int(slot.detail)}-{slot.viewport}"
                data = meshes[f"{label}/{shape}"]
                parts = {key: SimpleNamespace(**obj) for key, obj in data.items()}
                build.make(raw, dest, art, library, name, slot, style, parts)
        run_ps(shell, "tools/models/compile.ps1", "-CodeWalker", cw, "-BuildDir", stage)
        models = stage / "variants"
        for label in build.STYLES:
            for name in build.SLOTS:
                if not (models / label / (name + ".ydr")).is_file():
                    raise ValueError("Incomplete model set. Profile was not changed.")
        (models / "source.sha256").write_text(Apply.digest(source), encoding="ascii")
        if VARIANTS.exists():
            import uuid
            VARIANTS.rename(PRIVATE / ("previous-models-" + uuid.uuid4().hex))
        models.rename(VARIANTS)


def start():
    Apply.require(os.name == "nt" and sys.version_info >= (3, 11),
                  "Phone Switcher requires Windows and Python 3.11 or newer.")
    Apply.require((ROOT / "PhoneSwitcher.asi").is_file() and (ROOT / "designs").is_dir(),
                  "Extract the full Windows ZIP from GitHub Releases before running setup.")
    print("Phone Switcher 0.1.0  |  GTA V Enhanced  |  Story Mode only\n")
    print("Close the game. Keep this folder outside the game, including its private backup.")
    Apply.plain(PRIVATE)
    installed = STATE.is_file()
    if installed:
        value = input("\n1  Apply saved choices\n2  Restore previous files\n0  Exit\n> ").strip()
    else:
        value = input("\n1  Set up a Story Mode profile\n0  Exit\n> ").strip()
    if value not in (("1", "2") if installed else ("1",)):
        print("No changes.")
        return
    Apply.idle()
    if installed:
        profile = Path(json.loads(Apply.plain(STATE).read_bytes())["profile"])
        print("Profile:", profile)
    else:
        profile = directory("Folder containing mods\\x64c.rpf (select the parent of mods)")
    command = [sys.executable, "-I", "-B", ROOT / "installer" / "Apply.py", "--profile", profile]
    if value == "2":
        subprocess.run([*command, "--restore"], check=True)
        return
    Apply.require(not ROOT.is_relative_to(profile) and not profile.is_relative_to(PRIVATE),
                  "Extract the ZIP outside the Story Mode profile.")
    source = Apply.plain((STATE.parent if installed else profile / "mods") / "x64c.rpf")
    Apply.require(source.is_file(), f"Expected an editable Story Mode archive at {source}")
    prefs = json.loads(Apply.plain(PREFS).read_bytes()) if PREFS.is_file() else {}
    saved = Path(prefs.get("codewalker", ""))
    if prefs and (saved / "CodeWalker.Core.dll").is_file():
        cw = saved
    else:
        cw = directory("Trusted CodeWalker folder containing CodeWalker.Core.dll")
    for item in ("CodeWalker.Core.dll", "SharpDX.dll", "SharpDX.Mathematics.dll", "ShadersGen9Conversion.xml"):
        Apply.require((cw / item).is_file(), f"Missing CodeWalker component: {item}")
    shell = Path(os.environ["ProgramFiles"]) / "PowerShell" / "7" / "pwsh.exe"
    if not shell.is_file():
        shell = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    Apply.require(shell.is_file(), "PowerShell was not found.")
    PRIVATE.mkdir(exist_ok=True)
    Apply.write(PREFS, json.dumps(dict(codewalker=str(cw))).encode())
    Apply.plain(VARIANTS)
    cached = VARIANTS / "source.sha256"
    if not cached.is_file() or cached.read_text(encoding="ascii") != Apply.digest(source):
        compile_phones(source, shell, cw)
    subprocess.run([*command, "--variants", VARIANTS, "--shell", shell, "--codewalker", cw], check=True)
    print("Ready. Start Story Mode and press F7.")


if __name__ == "__main__":
    try:
        start()
    except (OSError, EOFError, ValueError, KeyError, subprocess.SubprocessError) as error:
        sys.exit(f"Setup stopped: {error}")
