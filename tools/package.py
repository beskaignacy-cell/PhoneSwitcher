"""Build a redistributable ZIP without reading any game templates or installed user profile."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "models"))
from build import STYLES, SLOTS
from materials import atlas, wallpaper
from mesh import Build

FILES = (
    "PhoneSwitcher.cmd", "INSTALL.txt", "config/catalog.ini", "config/settings.ini",
    "config/phones.ini", "tools/models/build.py", "tools/models/compile.ps1",
    "tools/Apply-Phones.ps1", "installer/Apply.py", "installer/Install.py",
    "installer/Export-Templates.ps1",
)


def render_inputs():
    """Only original procedural geometry and textures. No YDRs, RPFs or XML exports."""
    meshes = {}
    for label, style in STYLES.items():
        for name, slot in SLOTS.items():
            shape = "lod" if name.endswith("_lod") else f"{int(slot.detail)}-{slot.viewport}"
            key = f"{label}/{shape}"
            if key in meshes:
                continue
            model = Build(style, slot.detail)
            parts = model.distant() if shape == "lod" else model.make(slot.viewport)
            meshes[key] = {mat: dict(v=obj.v, f=obj.f) for mat, obj in parts.items()}
    yield "designs/meshes.json", json.dumps(meshes, separators=(",", ":"), allow_nan=False).encode()
    with tempfile.TemporaryDirectory() as tmp:
        for style in STYLES.values():
            for kind, render in (("a", atlas), ("s", wallpaper)):
                path = Path(tmp) / f"{kind}{style}.dds"
                render(style, path)
                yield "designs/" + path.name, path.read_bytes()


def contents(asi):
    data = asi.read_bytes()
    offset = struct.unpack_from("<I", data, 60)[0]
    if data[:2] != b"MZ" or data[offset:offset+6] != b"PE\x00\x00\x64\x86" or b"ScriptHookV.dll" not in data:
        raise ValueError("Expected a compiled x64 Script Hook V plugin")
    yield "PhoneSwitcher.asi", data
    for name in FILES:
        yield name, (ROOT / name).read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
    for label in STYLES:
        name = f"assets/previews/{label}.png"
        yield name, (ROOT / name).read_bytes()
    yield from render_inputs()


def pack(asi, out):
    with zipfile.ZipFile(out, "x", compression=zipfile.ZIP_DEFLATED) as z:
        for name, data in contents(asi):
            info = zipfile.ZipInfo("PhoneSwitcher/" + name, date_time=(2026, 12, 26, 0, 0, 0))
            info.create_system = 0
            info.external_attr = 32
            z.writestr(info, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    with zipfile.ZipFile(out) as z:
        assert z.testzip() is None
        print(len(z.namelist()), "files in", out)
    print("SHA256", hashlib.sha256(out.read_bytes()).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--asi", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    pack(args.asi, args.output)
