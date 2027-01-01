"""Generate all style and slot combinations from local Enhanced YDR templates."""

import argparse
import copy
import math
import shutil
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path

STYLES = {"pink15": 15, "black17": 17, "orange17pro": 175, "burgundy18pro": 185}


@dataclass(frozen=True)
class Slot:
    """The game controls the anchor, screen target and UVs independently of the finish."""

    screen: str = "phone_screen"
    target: str = "wallpaper"
    viewport: str | None = "player"
    detail: bool = False
    y: float = -0.00293
    colour: str = "235 240 255 255"
    scale: float = 1.0


SLOTS = {
    # Michael
    "prop_phone_ing": Slot(target="external", detail=True, y=-0.003074646),
    "prop_player_phone_01": Slot(),
    # Trevor
    "prop_phone_ing_02": Slot(
        target="external", detail=True, y=-0.0053863525, colour="225 230 255 255"
    ),
    "prop_phone_ing_02_lod": Slot(
        target="external", y=-0.0053863525, colour="0 0 255 255"
    ),
    # Franklin
    "prop_phone_ing_03": Slot(
        target="external", detail=True, y=-0.0036392212, colour="237 240 255 255"
    ),
    "prop_phone_ing_03_lod": Slot(
        target="external", y=-0.0036392212, colour="0 0 255 255"
    ),
    "prop_phone_cs_frank": Slot(
        "script_rt_npcphone",
        "script",
        detail=True,
        y=-0.0036392212,
        colour="237 240 255 255",
    ),
    # Shared secondary props
    "prop_npc_phone": Slot(
        "script_rt_npcphone", "external", "npc", y=-0.0029296875, colour="0 0 255 255"
    ),
    "prop_npc_phone_02": Slot("phone_screen_npc", viewport=None),
    "prop_amb_phone": Slot("prop_amb_phone_screen", viewport=None),
    "p_amb_phone_01": Slot("phone_screen2", viewport=None, scale=0.91),
    "p_cs_cam_phone": Slot(),
    "prop_player_phone_02": Slot("phone_screen2", viewport=None),
}


def source(raw, name):
    return ET.parse(raw / (name + ".ydr.xml")).getroot()


def v3(a, b, c):
    return {"x": str(a), "y": str(b), "z": str(c)}


def setbb(mn, mx, node):
    for k, data in [("Min", mn), ("Max", mx)]:
        label = "BoundingBox" + k
        child = node.find(label)
        if child is None:
            child = ET.SubElement(node, label)
        child.attrib = v3(*data)
        if node.tag == "Item":
            child.set("w", str(data[0]))


def addtexture(dictionary, name, width, height, mips):
    tx = ET.SubElement(dictionary, "Item")
    for tag, val in [
        ("Name", name),
        ("Unk32", 0),
        ("Usage", "DIFFUSE"),
        ("UsageFlags", "0"),
        ("ExtraFlags", 0),
        ("Width", width),
        ("Height", height),
        ("MipLevels", mips),
        ("Format", "D3DFMT_DXT1"),
        ("FileName", name + ".dds"),
    ]:
        e = ET.SubElement(tx, tag)
        if isinstance(val, int):
            e.set("value", str(val))
        else:
            e.text = val


def shader(lib, mat, tex):
    # Standard enhanced default_spec and emissive materials
    s = copy.deepcopy(lib[2 if mat == "screen" else 0])
    s.find('Parameters/Item[@name="DiffuseSampler"]/Name').text = tex
    if mat != "screen":
        fres, fall, level = {
            "satin": (0.91, 72, 0.25),
            "polish": (0.73, 195, 0.68),
            "optics": (0.9, 300, 0.48),
            "glass": (0.98, 180, 0.21),
        }[mat]
        for prop, val in zip(
            ("specularFresnel", "specularFalloffMult", "specularIntensityMult"),
            (fres, fall, level),
        ):
            s.find('Parameters/Item[@name="' + prop + '"]').set("x", str(val))
    return s


def bounds(coords):
    axes = list(zip(*coords))
    return [min(axis) for axis in axes], [max(axis) for axis in axes]


def newgeo(i, geometry, container, coords, colours):
    g = ET.SubElement(container, "Item")
    ET.SubElement(g, "ShaderIndex", value=str(i))
    setbb(*bounds(coords), g)
    vb = ET.SubElement(g, "VertexBuffer")
    ET.SubElement(vb, "Flags", value="0")
    layout = ET.SubElement(vb, "Layout", type="GTAV1")
    for k in ["Position", "Normal", "Colour0", "TexCoord0"]:
        ET.SubElement(layout, k)

    def numbers(row):
        return " ".join(f"{j:.9g}" for j in row)

    buff = [
        "   ".join([numbers(coord), numbers(row[3:6]), colours, numbers(row[6:])])
        for coord, row in zip(coords, geometry.v)
    ]
    ET.SubElement(vb, "Data").text = "\n" + "\n".join(buff) + "\n"
    inds = [index for face in geometry.f for index in face]
    ET.SubElement(ET.SubElement(g, "IndexBuffer"), "Data").text = (
        "\n"
        + "\n".join(
            " ".join(str(i) for i in inds[j : j + 24]) for j in range(0, len(inds), 24)
        )
        + "\n"
    )


def make(raw, dest, art, shader_lib, name, slot, style, parts=None):
    root = source(raw, name)
    dst = dest / (name + ".ydr")
    dst.mkdir(exist_ok=True, parents=True)
    # Anchor low-detail versions to their full-detail counterparts.
    base = source(raw, name.removesuffix("_lod"))
    mid = [float(base.find("BoundingSphereCenter").get(key)) for key in "xyz"]
    mid[1] = (slot.y + 0.00293) * slot.scale
    if name == "prop_phone_ing":
        mid[1] = 0.0
        mid[2] = 0.00136
    groups = root.find("ShaderGroup")
    script = groups.find('TextureDictionary/Item[Name="script_rt_npcphone"]')
    groups.clear()
    dictionary = ET.SubElement(groups, "TextureDictionary")
    matname = f"mia_hardware_{style}"
    addtexture(dictionary, matname, 256, 256, 4)
    shutil.copyfile(art / f"a{style}.dds", dst / (matname + ".dds"))
    filename = slot.screen + ".dds"
    if slot.target == "script":
        if (
            script is None
            or script.findtext("Usage") != "SCRIPT"
            or script.findtext("FileName") != filename
        ):
            raise ValueError(f"{name}: missing embedded script target")
        dictionary.append(script)
        shutil.copyfile(raw / dst.name / filename, dst / filename)
    elif slot.target == "wallpaper":
        addtexture(dictionary, slot.screen, 256, 512, 5)
        shutil.copyfile(art / f"s{style}.dds", dst / filename)

    shaders = ET.SubElement(groups, "Shaders")
    root.find("FlagsHigh").set("value", "1")
    container = root.find("DrawableModelsHigh/Item/Geometries")
    container.clear()
    if parts is None:
        from mesh import Build
        model = Build(style, slot.detail)
        parts = model.distant() if name.endswith("_lod") else model.make(slot.viewport)
    points = []
    for i, (mat, geometry) in enumerate(parts.items()):
        is_screen = mat == "screen"
        shaders.append(shader(shader_lib, mat, slot.screen if is_screen else matname))
        colours = slot.colour if is_screen else "237 237 255 255"
        coords = [[float(v[n]) * slot.scale * 0.001 + mid[n] for n in range(3)]
                  for v in geometry.v]
        for xyz in coords:
            if is_screen:
                xyz[1] = slot.y * slot.scale
            elif name == "prop_phone_ing" and mat in ("glass", "optics") and xyz[1] < -0.003:
                # Michael's screen sits a fraction of a millimetre ahead of the frame.
                xyz[1] -= 0.00016
        points.extend(coords)
        newgeo(i, geometry, container, coords, colours)
    lo, hi = bounds(points)
    setbb(lo, hi, root)
    root.find("BoundingSphereCenter").attrib = v3(*[(a+b)*0.5 for a,b in zip(lo,hi)])
    root.find("BoundingSphereRadius").set(
        "value", str(math.dist(lo, hi) * 0.5 + 1e-5)
    )
    ET.indent(root, space=" ")
    ET.ElementTree(root).write(
        dest / (name + ".ydr.xml"), encoding="UTF-8", xml_declaration=True
    )


def build(raw, directory):
    from materials import atlas, wallpaper
    shader_lib = source(raw, "prop_npc_phone").find("ShaderGroup/Shaders")
    art = directory / "art"
    for label, style in STYLES.items():
        dest = directory / "gen" / label
        atlas(style, art / f"a{style}.dds")
        wallpaper(style, art / f"s{style}.dds")
        for name, slot in SLOTS.items():
            make(raw, dest, art, shader_lib, name, slot, style)
        print(f"{label}: generated {len(SLOTS)} models")


def paths():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--templates", type=Path, required=True, help="Local exports from CodeWalker"
    )
    parser.add_argument(
        "--build-dir",
        type=Path,
        required=True,
        help="Private directory for intermediate files and variants",
    )
    args = parser.parse_args()
    return args.templates.resolve(), args.build_dir.resolve()


if __name__ == "__main__":
    build(*paths())
