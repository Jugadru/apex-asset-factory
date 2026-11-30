"""Build the four explicit GT assets inside Blender 5.3."""
import argparse
import json
import math
from pathlib import Path
import sys

import bpy
from mathutils import Quaternion, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from profiles import ASSETS
from geometry import pack
from gt import design

DEFAULT_ASSET = "gt"


MATERIALS = {
    "Paint": ((1.,1.,1.), .32, .30),
    "Roof": ((.013,.16,.19), .35, .28),
    "Glass": ((.026,.049,.065), .22, .16),
    "Trim": ((.012,.016,.021), .16, .48),
    "Carbon": ((.025,.033,.040), .30, .33),
    "Metal": ((.25,.29,.34), .88, .34),
    "Alloy": ((.12,.16,.20), .77, .25),
    "Gold": ((.88,.47,.12), .63, .30),
    "Rubber": ((.021,.024,.027), .03, .73),
    "LampHousing": ((.060,.091,.112), .47, .28),
    "Lamp": ((.40,.81,1.), .22, .22),
    "Tail": ((.66,.016,.029), .26, .24),
}


def image_node(tree, image, uv_name):
    uv = tree.nodes.new("ShaderNodeUVMap")
    uv.uv_map = uv_name
    node = tree.nodes.new("ShaderNodeTexImage")
    node.image = image
    tree.links.new(uv.outputs["UV"], node.inputs["Vector"])
    return node


def make_materials(out, palette=None):
    paint = bpy.data.images.load(str(out / "textures/livery-ion.png"))
    normal = bpy.data.images.load(str(out / "textures/micro-normal.png"))
    roughness = bpy.data.images.load(str(out / "textures/micro-roughness.png"))
    normal.colorspace_settings.name = "Non-Color"
    roughness.colorspace_settings.name = "Non-Color"
    white = bpy.data.images.new("UV0 Neutral Base", width=4, height=4, alpha=False)
    white.generated_color = (1.,1.,1.,1.)
    paint.pack()
    normal.pack()
    roughness.pack()
    white.pack()
    result = {}
    for name, (color, metallic, roughness_value) in (MATERIALS | (palette or {})).items():
        material = bpy.data.materials.new(name)
        material.diffuse_color = (*color,1.)
        material.use_backface_culling = True
        tree = material.node_tree
        bsdf = tree.nodes.get("Principled BSDF")
        bsdf.inputs["Base Color"].default_value = (*color,1.)
        bsdf.inputs["Metallic"].default_value = metallic
        bsdf.inputs["Roughness"].default_value = roughness_value
        if name == "Paint":
            tex = image_node(tree, paint, "UV0")
            tree.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
        else:
            # Godot must identify UV0 as primary even for nominally solid colors.
            tex = image_node(tree, white, "UV0")
            multiply = tree.nodes.new("ShaderNodeMix")
            multiply.data_type = "RGBA"
            multiply.blend_type = "MULTIPLY"
            for socket in multiply.inputs:
                if socket.identifier == "Factor_Float":
                    socket.default_value = 1.
                elif socket.identifier == "A_Color":
                    socket.default_value = (*color,1.)
                elif socket.identifier == "B_Color":
                    tree.links.new(tex.outputs["Color"], socket)
            tree.links.new(next(port for port in multiply.outputs if port.type == "RGBA"),
                           bsdf.inputs["Base Color"])
        if name in {"Paint","Roof","Rubber","Carbon","Metal","Alloy"}:
            tex = image_node(tree, normal, "UV0")
            bump = tree.nodes.new("ShaderNodeNormalMap")
            bump.uv_map = "UV0"
            bump.inputs["Strength"].default_value = .35 if name == "Rubber" else .17
            tree.links.new(tex.outputs["Color"], bump.inputs["Color"])
            tree.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
            tex = image_node(tree, roughness, "UV0")
            multiply = tree.nodes.new("ShaderNodeMath")
            multiply.operation = "MULTIPLY"
            multiply.inputs[1].default_value = roughness_value / .86
            tree.links.new(tex.outputs["Color"], multiply.inputs[0])
            tree.links.new(multiply.outputs[0], bsdf.inputs["Roughness"])
        if name in {"Lamp","Tail"}:
            bsdf.inputs["Emission Color"].default_value = (*color,1.)
            bsdf.inputs["Emission Strength"].default_value = .65 if name == "Lamp" else .85
        result[name] = material
    return result


def select(objects):
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]


def bake_ao(out, level, objects, materials, asset=DEFAULT_ASSET):
    """Bake on a disposable joined copy, with the source UV2 layout as the target."""
    scene = bpy.context.scene
    scene.render.image_settings.file_format = "PNG"
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 12
    scene.render.bake.margin = 4
    scene.render.bake.margin_type = "EXTEND"
    shared = bpy.data.materials.new("Temporary AO Target")
    image = bpy.data.images.new(f"{asset.upper()} LOD{level} AO", width=2048, height=2048, alpha=False)
    image.colorspace_settings.name = "Non-Color"
    node = image_node(shared.node_tree, image, "UV2")
    shared.node_tree.nodes.active = node
    copies = []
    for obj in objects:
        clone = obj.copy()
        clone.data = obj.data.copy()
        bpy.context.collection.objects.link(clone)
        clone.data.materials.clear()
        clone.data.materials.append(shared)
        copies.append(clone)
        obj.hide_render = True
    select(copies)
    bpy.ops.object.join()
    combined = bpy.context.object
    combined.data.uv_layers.active = combined.data.uv_layers["UV2"]
    combined.data.uv_layers["UV2"].active_render = True
    bpy.ops.object.bake(type="AO", uv_layer="UV2")
    image.filepath_raw = str(out / "textures" / f"{asset}-lod{level}-ao.png")
    image.file_format = "PNG"
    image.save()
    image.pack()
    bpy.data.objects.remove(combined, do_unlink=True)
    for obj in objects:
        obj.hide_render = False
    group = bpy.data.node_groups.new("glTF Material Output", "ShaderNodeTree")
    group.interface.new_socket(name="Occlusion", in_out="INPUT", socket_type="NodeSocketFloat")
    for material in materials.values():
        tree = material.node_tree
        occlusion = tree.nodes.new("ShaderNodeGroup")
        occlusion.node_tree = group
        texture = image_node(tree, image, "UV2")
        tree.links.new(texture.outputs["Color"], occlusion.inputs["Occlusion"])


def camera(name, location, aim, lens):
    bpy.ops.object.camera_add(location=location)
    obj = bpy.context.object
    obj.name = name
    obj.rotation_euler = (Vector(aim) - obj.location).to_track_quat("-Z","Y").to_euler()
    obj.data.lens = lens
    return obj


def studio(out, level, render, asset=DEFAULT_ASSET):
    scene = bpy.context.scene
    scene.render.image_settings.file_format = "PNG"
    scene.world = bpy.data.worlds.new("Studio World")
    scene.world.color = (.20,.20,.20)
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 24
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 1120
    scene.render.resolution_y = 680
    scene.render.resolution_percentage = 100
    scene.view_settings.view_transform = "AgX"
    bpy.ops.mesh.primitive_plane_add(size=200, location=(0,0,-.017))
    floor = bpy.context.object
    floor.name = "Studio Floor"
    material = bpy.data.materials.new("Studio Slate")
    material.diffuse_color = (.073,.09,.113,1)
    material.node_tree.nodes.get("Principled BSDF").inputs["Base Color"].default_value = (.073,.09,.113,1)
    floor.data.materials.append(material)
    for name, loc, target, energy, size, color in (
        ("Key", (1.8, 3.0, 6.4), (0,0,.5), 1250, 5., (.88,.94,1)),
        ("Edge", (-2.5,-3.9,4.0), (0,-.8,.4), 1050, 4., (.54,.79,1)),
        ("Fill", (4,-.4,2.5), (0,0,.4), 610, 4., (1,.83,.62)),
    ):
        data = bpy.data.lights.new(name, "AREA")
        data.energy, data.size, data.color = energy, size, color
        light = bpy.data.objects.new(name,data)
        bpy.context.collection.objects.link(light)
        light.location = loc
        light.rotation_euler = (Vector(target)-light.location).to_track_quat("-Z","Y").to_euler()
    front = camera("Front Three Quarter",(5.9,6.5,2.9),(0,.12,.54),53)
    rear = camera("Rear Three Quarter",(-6.2,-6.7,2.8),(0,-.13,.5),55)
    scene.camera = front
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(out / f"apex-{asset}-lod{level}.blend"))
    if render:
        for view in (front, rear):
            scene.camera = view
            direction = "front" if view == front else "rear"
            scene.render.filepath = str(out / "captures" / f"blender-lod{level}-{direction}.png")
            bpy.ops.render.render(write_still=True)


def add_legacy_anchors(objects, asset=DEFAULT_ASSET):
    """Keep the complete historical public node interface at all four levels."""
    contract = json.loads((Path(__file__).parent / f"godot/legacy-{asset}-contract.json").read_text())
    existing = {obj.name for obj in objects}
    anchors = []
    for name, transform in contract["nodes"].items():
        if name in existing:
            continue
        ax, ay, az = transform["position"]
        qx, qy, qz, qw = transform["rotation"]
        obj = bpy.data.objects.new(name, None)
        bpy.context.collection.objects.link(obj)
        obj.location = (ax, -az, ay)
        obj.rotation_mode = "QUATERNION"
        obj.rotation_quaternion = Quaternion((qw, qx, -qz, qy))
        obj.empty_display_size = .04
        anchors.append(obj)
    return anchors


def build(out, level, render, bake, asset=DEFAULT_ASSET):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    (out / "captures").mkdir(exist_ok=True)
    (out / "godot/assets").mkdir(parents=True, exist_ok=True)
    if asset == "monoposto-moderno":
        from monoposto_moderno import PALETTE, design as design_moderno
        materials = make_materials(out, PALETTE)
        parts = design_moderno(level)
    elif asset == "monoposto-2012":
        from monoposto_2012 import PALETTE, design as design_monoposto
        materials = make_materials(out, PALETTE)
        parts = design_monoposto(level)
    elif asset == "endurance":
        from endurance import PALETTE, design as design_endurance
        materials = make_materials(out, PALETTE)
        parts = design_endurance(level)
    else:
        materials = make_materials(out)
        parts = design(level)
    atlas = pack(parts)
    objects = [part.build(materials, atlas) for part in parts]
    if bake:
        bake_ao(out, level, objects, materials, asset)
    select(objects + add_legacy_anchors(objects, asset))
    bpy.ops.export_scene.gltf(
        filepath=str(out / "godot/assets" / f"apex-{asset}-lod{level}.glb"),
        export_format="GLB", use_selection=True, export_tangents=True,
        export_texcoords=True, export_yup=True, export_apply=False,
    )
    studio(out, level, render, asset)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("level", type=int, choices=range(4))
    parser.add_argument("--asset", choices=ASSETS, default=DEFAULT_ASSET)
    parser.add_argument("--render", action="store_true")
    parser.add_argument("--skip-bake", action="store_true")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    build(args.output.resolve(), args.level, args.render, not args.skip_bake, args.asset)


if __name__ == "__main__":
    main()
