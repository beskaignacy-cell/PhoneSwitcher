"""Render menu thumbnails using Blender 5.2 in background mode.

blender -b --factory-startup --python-exit-code 1 --python tools/preview.py -- EXPORTS [OUTPUT]

EXPORTS must contain CodeWalker XML files and adjacent <name>.ydr/
texture directories. Each model can also live in its own ID subfolder.
"""
import math
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import bpy
from mathutils import Vector


MODELS = {
    'pink15': ('prop_npc_phone_02', '15'),
    'black17': ('prop_npc_phone', '17'),
    'orange17pro': ('prop_amb_phone', '175'),
    'burgundy18pro': ('prop_phone_ing', '185'),
}


def studio():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = 12
    scene.cycles.max_bounces = 4
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 2
    scene.cycles.use_denoising = True
    scene.cycles.device = 'CPU'
    scene.render.resolution_x = 512
    scene.render.resolution_y = 1024
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGBA'
    scene.render.image_settings.color_depth = '8'
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.look = 'AgX - Medium High Contrast'
    scene.view_settings.exposure = -0.08
    scene.world = bpy.data.worlds.new('Studio')
    scene.world.use_nodes = True
    sky = scene.world.node_tree.nodes.get('Background')
    sky.inputs['Color'].default_value = (.82, .88, 1, 1)
    sky.inputs['Strength'].default_value = .38

    def light(name, position, power, width, height, color=(1., 1., 1.)):
        lamp = bpy.data.lights.new(name, type='AREA')
        lamp.shape = 'RECTANGLE'
        lamp.size, lamp.size_y = width, height
        lamp.energy, lamp.color = power, color
        obj = bpy.data.objects.new(name, lamp)
        scene.collection.objects.link(obj)
        obj.location = position
        obj.rotation_euler = (-obj.location).to_track_quat('-Z', 'Y').to_euler()

    light('Softbox', (-3.2, -2.8, 3.8), 455, 3.1, 2.25, (1., .945, .905))
    light('Edge light', (-2.2, .64, 1.35), 55, .25, 1.8)
    light('Upper strip', (1., 1.3, 3.2), 250, 5, .9)
    light('Silver strip', (3.7, -1., .6), 145, .85, 3.5, (.85, .91, 1.))
    light('Front fill', (-.6, -4.5, 1.2), 75, 4, 3.2)
    light('Lower bounce', (0., -1.8, -2.5), 56, 3, 2.5)
    bpy.ops.object.camera_add(location=(0, -8, 1.15))
    cam = bpy.context.object
    cam.data.type = 'ORTHO'
    cam.data.ortho_scale = 1.54
    cam.rotation_euler = (-cam.location).to_track_quat('-Z', 'Y').to_euler()
    scene.camera = cam
    return scene


def material(index, atlas):
    rough, metal = [(.34, .32), (.19, .62), (.16, .18), (.22, .15), (.20, .15)][index]
    mat = bpy.data.materials.new(f'Finish {index}')
    mat.use_nodes = True
    tree = mat.node_tree
    shader = tree.nodes.get('Principled BSDF')
    shader.inputs['Roughness'].default_value = rough
    shader.inputs['Metallic'].default_value = metal
    shader.inputs['Base Color'].default_value = (.017, .017, .02, 1.)
    if index != 4:
        texture = tree.nodes.new('ShaderNodeTexImage')
        texture.image = atlas
        tree.links.new(texture.outputs['Color'], shader.inputs['Base Color'])
    return mat


def load_phone(scene, path, style):
    xml = ET.parse(path)
    atlas_path = path.with_suffix('') / f'mia_hardware_{style}.dds'
    atlas = bpy.data.images.load(str(atlas_path))
    if atlas.size[0] == 0:
        raise ValueError(f'Cannot load {atlas_path}')
    center = tuple((float(xml.find('BoundingBoxMin').get(axis)) +
                    float(xml.find('BoundingBoxMax').get(axis))) * .5 for axis in 'xyz')
    objects = []
    for geom in xml.findall('DrawableModelsHigh/Item/Geometries/Item'):
        index = int(geom.find('ShaderIndex').get('value'))
        rows = [list(map(float, row.split())) for row in
                geom.findtext('VertexBuffer/Data').splitlines() if row.strip()]
        indices = list(map(int, geom.findtext('IndexBuffer/Data').split()))
        vertices = [((center[0]-v[0])*10, (center[1]-v[1])*10, (v[2]-center[2])*10)
                    for v in rows]
        faces = [indices[i:i+3] for i in range(0, len(indices), 3)]
        mesh = bpy.data.meshes.new(f'Layer {index}')
        mesh.from_pydata(vertices, [], faces)
        mesh.update()
        mesh.materials.append(material(index, atlas))
        uv = mesh.uv_layers.new(name='Atlas')
        for i, loop in enumerate(mesh.loops):
            row = rows[loop.vertex_index]
            uv.data[i].uv = (row[-2], 1 - row[-1])
        for polygon in mesh.polygons:
            polygon.use_smooth = True
        mesh.normals_split_custom_set_from_vertices([(-v[3], -v[4], v[5]) for v in rows])
        obj = bpy.data.objects.new(mesh.name, mesh)
        scene.collection.objects.link(obj)
        obj.rotation_euler.z = math.radians(21.)
        objects.append(obj)
    if not objects:
        raise ValueError(f'No phone geometry in {path}')
    return objects


def main(args):
    exports = Path(args[0]).resolve()
    output = (Path(args[1]).resolve() if len(args) > 1 else
              Path(__file__).resolve().parents[1] / 'assets' / 'previews')
    output.mkdir(parents=True, exist_ok=True)
    scene = studio()
    for model, (name, style) in MODELS.items():
        folder = exports / model if (exports / model).is_dir() else exports
        objects = load_phone(scene, folder / f'{name}.ydr.xml', style)
        scene.render.filepath = str(output / f'{model}.png')
        bpy.ops.render.render(write_still=True)
        for obj in objects:
            bpy.data.objects.remove(obj, do_unlink=True)


if __name__ == '__main__':
    main(sys.argv[sys.argv.index('--')+1:])
