"""Check the model set after compile.ps1 has reloaded each YDR and re-exported its XML."""

import numpy as np
from build import SLOTS, STYLES, paths, source

SAMPLER = 'Parameters/Item[@name="DiffuseSampler"]/Name'
GEOMETRIES = "DrawableModelsHigh/Item/Geometries/Item"


def buffers(geom):
    vertices = np.fromstring(geom.findtext("VertexBuffer/Data"), sep=" ").reshape(
        -1, 12
    )
    triangles = np.fromstring(
        geom.findtext("IndexBuffer/Data"), dtype=np.int32, sep=" "
    ).reshape(-1, 3)
    return vertices, triangles


def check_shape(geom, expected):
    v, f = buffers(geom)
    ev, ef = buffers(expected)
    np.testing.assert_allclose(v, ev, rtol=1.0e-5, atol=2.0e-6)
    np.testing.assert_array_equal(f, ef)
    assert np.min(f) >= 0 and np.max(f) < len(v)
    assert np.isfinite(v).all() and np.max(abs(v[:, :3])) <= 0.076
    assert np.max(abs(np.linalg.norm(v[:, 3:6], axis=1) - 1)) < 1e-4
    assert np.min(v[:, 10:]) >= 0 and np.max(v[:, 10:]) <= 1
    xyz = v[f, :3]
    face_normals = np.cross(xyz[:, 1] - xyz[:, 0], xyz[:, 2] - xyz[:, 0])
    assert np.min(np.linalg.norm(face_normals, axis=1)) > 1.0e-13
    assert np.min((face_normals * v[f, 3:6].mean(axis=1)).sum(axis=1)) > 0
    return v


def check_screen(v, slot):
    assert np.max(abs(v[:, 1] - slot.y * slot.scale)) < 1.0e-7
    assert v[:, 4].max() < -0.99
    assert v[v[:, 0].argmin(), 10] < 0.01 and v[v[:, 0].argmax(), 10] > 0.99
    assert v[v[:, 2].argmin(), 11] > 0.99 and v[v[:, 2].argmax(), 11] < 0.01
    assert np.all(v[:, 6:10] == np.fromstring(slot.colour, sep=" "))
    return np.concatenate([v[:, :3].min(axis=0), v[:, :3].max(axis=0)])


def check_model(raw, folder, label, style, name, slot):
    original = source(raw, name)
    expected = source(folder / "gen" / label, name)
    root = source(folder / "verified" / label, name)
    assert root.findtext("Name") == original.findtext("Name")
    bones = "Skeleton/Bones/Item/Name"
    assert [i.text for i in root.findall(bones)] == [
        i.text for i in original.findall(bones)
    ]
    assert len(root.findall("Lights/Item")) == len(original.findall("Lights/Item"))
    assert (root.find("Bounds") is None) == (original.find("Bounds") is None)
    if original.find("Bounds") is not None:
        assert root.find("Bounds").attrib == original.find("Bounds").attrib
    for level in ["High", "Med", "Low", "Vlow"]:
        tag = "LodDist" + level
        assert root.find(tag).attrib == original.find(tag).attrib
        tag = "DrawableModels" + level + "/Item"
        assert len(root.findall(tag)) == len(original.findall(tag))
    hardware = f"mia_hardware_{style}"
    textures = {
        i.findtext("Name"): i
        for i in root.findall("ShaderGroup/TextureDictionary/Item")
    }
    required = {hardware}
    if slot.target != "external":
        required.add(slot.screen)
    assert set(textures) == required
    for key, texture in textures.items():
        usage = (
            "SCRIPT" if key == slot.screen and slot.target == "script" else "DIFFUSE"
        )
        assert texture.findtext("Usage") == usage
        original_tx = expected.find(f'ShaderGroup/TextureDictionary/Item[Name="{key}"]')
        for field in ("Width", "Height", "MipLevels"):
            assert texture.find(field).attrib == original_tx.find(field).attrib
        assert texture.findtext("Format") == original_tx.findtext("Format")
        path = f"{name}.ydr/{key}.dds"
        assert (folder / "gen" / label / path).read_bytes()[128:] == (
            folder / "verified" / label / path
        ).read_bytes()[128:]
    geoms = root.findall(GEOMETRIES)
    shaders = root.findall("ShaderGroup/Shaders/Item")
    expected_shaders = expected.findall("ShaderGroup/Shaders/Item")
    assert (
        len(geoms)
        == len(shaders)
        == len(expected_shaders)
        == (2 if name.endswith("_lod") else 5)
    )
    screen = None
    for i, (geom, ref, shader, exp) in enumerate(
        zip(geoms, expected.findall(GEOMETRIES), shaders, expected_shaders, strict=True)
    ):
        assert int(geom.find("ShaderIndex").attrib["value"]) == i
        assert shader.findtext("Name") == exp.findtext("Name")
        assert shader.findtext("FileName") == exp.findtext("FileName")
        tex = shader.findtext(SAMPLER).lower()
        assert tex == exp.findtext(SAMPLER).lower()
        vertices = check_shape(geom, ref)
        if i == len(geoms) - 1:
            assert tex == slot.screen
            screen = check_screen(vertices, slot)
        else:
            assert tex == hardware
    return screen


def verify(raw, folder):
    if not __debug__:
        raise RuntimeError("Run without -O to enable checks.")
    anchors = {}
    for label, style in STYLES.items():
        binaries = folder / "variants" / label
        assert {file.name for file in binaries.iterdir()} == {
            name + ".ydr" for name in SLOTS
        }
        for name, slot in SLOTS.items():
            try:
                payload = (binaries / f"{name}.ydr").read_bytes()
                assert (
                    payload[:4] == b"RSC7"
                    and int.from_bytes(payload[4:8], "little") == 159
                )
                coords = check_model(raw, folder, label, style, name, slot)
                anchor = anchors.setdefault(name.removesuffix("_lod"), coords)
                np.testing.assert_allclose(coords, anchor, atol=1.0e-7)
            except Exception as error:
                raise RuntimeError(f"{label}/{name} failed verification") from error
        print(
            f"{label}: verified {len(SLOTS)} models, materials, screen bindings and anchors"
        )


if __name__ == "__main__":
    verify(*paths())
