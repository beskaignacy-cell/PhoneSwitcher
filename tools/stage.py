"""Build a private profile directory. This tool never launches GTA V or writes to Steam."""
import argparse
import configparser
import json
from pathlib import Path
import runpy
import shutil
import tempfile

ROOT = Path(__file__).resolve().parents[1]
api = runpy.run_path(str(ROOT / "tools" / "profile.py"))
Profile, digest = api["Profile"], api["digest"]
CW = ("CodeWalker.Core.dll", "SharpDX.dll", "SharpDX.Mathematics.dll", "ShadersGen9Conversion.xml")


def stage(args):
    out = args.output.resolve()
    shell = args.shell.resolve()
    source = args.archive.resolve()
    if not shell.is_file() or shell.name.lower() not in ("pwsh.exe", "powershell.exe"):
        raise ValueError("Provide the full path to PowerShell")
    if out.exists() or out.is_relative_to(ROOT) or out.is_relative_to(source.parent):
        raise ValueError("Choose a new private directory outside the source project and mods")
    if any((p / "GTA5_Enhanced.exe").exists() for p in (out, *out.parents)):
        raise ValueError("The private profile belongs outside the game directory")
    if source.name != "x64c.rpf" or source.parent.name != "mods":
        raise ValueError("Expected an editable mods/x64c.rpf from a Story Mode profile")
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as temp:
        folder = Path(temp) / "PhoneSwitcher"
        runtime = folder / "runtime"
        shutil.copytree(ROOT / "config", runtime)
        shutil.copytree(ROOT / "assets" / "previews", runtime / "previews")
        cfg = configparser.ConfigParser(interpolation=None)
        cfg.read(runtime / "catalog.ini", encoding="utf-8-sig")
        catalog = cfg["Catalog"]
        profile = Profile(folder)
        profile.choices()
        for index in range(1, catalog.getint("Count") + 1):
            model = catalog[str(index)]
            if not (runtime / "previews" / (model + ".png")).is_file():
                raise FileNotFoundError(f"Missing preview for {model}")
            files = list((args.variants / model).glob("*.ydr"))
            if len(files) != 13:
                raise ValueError(f"Expected 13 local variants for {model}")
            target = folder / "variants" / model
            target.mkdir(parents=True)
            for path in files:
                shutil.copy2(path, target)
        (folder / "CodeWalker").mkdir()
        inputs = {
            "PhoneSwitcher.asi": args.asi,
            "profile.py": ROOT / "tools" / "profile.py",
            "Apply-Phones.ps1": ROOT / "tools" / "Apply-Phones.ps1",
            **{"CodeWalker/" + name: args.codewalker / name for name in CW},
        }
        for name, path in inputs.items():
            shutil.copy2(path, folder / name)
        meta = dict(checksums={name: digest(folder / name) for name in inputs},
                    powershell=str(shell), base=digest(source))
        (folder / "local.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
        profile.prepare(source)
        folder.rename(out)
    print("Private profile prepared at", out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("archive", "asi", "codewalker", "variants", "shell", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    stage(parser.parse_args())
