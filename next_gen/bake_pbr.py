"""Bake the authored M01 material channels to each level’s independent UV2."""
import argparse
import json
from pathlib import Path
import sys

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build import select


def target_image(name, materials, color=False):
    image = bpy.data.images.new(name, width=2048, height=2048, alpha=True)
    image.colorspace_settings.name = "sRGB" if color else "Non-Color"
    for material in materials:
        nodes = material.node_tree.nodes
        target = nodes.get("APEX Bake Target") or nodes.new("ShaderNodeTexImage")
        target.name = "APEX Bake Target"
        target.image = image
        nodes.active = target
    return image


def emit_socket(material, socket_name):
    tree = material.node_tree
    surface = tree.nodes.get("Material Output").inputs["Surface"]
    principled = tree.nodes.get("Principled BSDF")
    socket = principled.inputs[socket_name]
    emission = tree.nodes.new("ShaderNodeEmission")
    if socket.is_linked:
        tree.links.new(socket.links[0].from_socket, emission.inputs["Color"])
    elif isinstance(socket.default_value, float):
        emission.inputs["Color"].default_value = (socket.default_value,) * 3 + (1,)
    else:
        emission.inputs["Color"].default_value = socket.default_value
    if socket_name == "Emission Color":
        emission.inputs["Strength"].default_value = principled.inputs["Emission Strength"].default_value
    tree.links.new(emission.outputs[0], surface)
    return tree, emission, principled, surface


def bake(asset, level, output):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 1
    scene.cycles.use_denoising = False
    original = [obj for obj in scene.objects if obj.type == "MESH" and "UV2" in obj.data.uv_layers]
    if not original:
        raise ValueError("No vehicle mesh with UV2")
    copies = []
    for obj in original:
        clone = obj.copy()
        clone.data = obj.data.copy()
        scene.collection.objects.link(clone)
        copies.append(clone)
        obj.hide_render = True
    select(copies)
    bpy.ops.object.join()
    low = bpy.context.object
    low.data.uv_layers.active = low.data.uv_layers["UV2"]
    materials = list(dict.fromkeys(low.data.materials))
    prefix = f"apex-{asset}-lod{level}"
    images = {}
    for channel, socket in (("albedo", "Base Color"), ("roughness", "Roughness"),
                            ("metallic", "Metallic"), ("emissive", "Emission Color")):
        image = target_image(f"{prefix}-{channel}", materials, channel in {"albedo", "emissive"})
        rewired = [emit_socket(material, socket) for material in materials]
        result = bpy.ops.object.bake(type="EMIT", uv_layer="UV2", margin=2)
        if "FINISHED" not in result:
            raise RuntimeError(f"Bake failed for {channel}")
        for tree, emission, principled, surface in rewired:
            tree.nodes.remove(emission)
            tree.links.new(principled.outputs["BSDF"], surface)
        images[channel] = image

    # Dense detail reference retains the authored shape and shader micro normal.
    high = low.copy()
    high.data = low.data.copy()
    scene.collection.objects.link(high)
    subdiv = high.modifiers.new("Detail reference tessellation", "SUBSURF")
    subdiv.subdivision_type = "SIMPLE"
    subdiv.levels = 1
    subdiv.render_levels = 1
    image = target_image(f"{prefix}-normal-projected", materials)
    select([low, high])
    bpy.context.view_layer.objects.active = low
    result = bpy.ops.object.bake(type="NORMAL", normal_space="TANGENT", uv_layer="UV2",
                                 use_selected_to_active=True, cage_extrusion=0.0002,
                                 max_ray_distance=0.001, margin=2)
    if "FINISHED" not in result:
        raise RuntimeError("Normal projection failed")
    images["normal-projected"] = image
    select([low])
    high.hide_render = True
    image = target_image(f"{prefix}-normal-self", materials)
    result = bpy.ops.object.bake(type="NORMAL", normal_space="TANGENT", uv_layer="UV2",
                                 use_selected_to_active=False, margin=2)
    if "FINISHED" not in result:
        raise RuntimeError("Surface reference bake failed")
    images["normal-self"] = image
    high.hide_render = False
    for channel, image in images.items():
        image.filepath_raw = str(output / f"{image.name}.png")
        image.file_format = "PNG"
        image.save()
    low.data.calc_loop_triangles()
    high.data.calc_loop_triangles()
    evaluated = high.evaluated_get(bpy.context.evaluated_depsgraph_get())
    evaluated.data.calc_loop_triangles()
    (output / f"{prefix}.json").write_text(json.dumps({
        "level": level, "resolution": 2048, "uv": "UV2", "margin_px": 2,
        "blender": bpy.app.version_string, "target_triangles": len(low.data.loop_triangles),
        "evaluated_detail_triangles": len(evaluated.data.loop_triangles),
        "normal_cage_extrusion_m": 0.0002, "normal_max_ray_distance_m": 0.001,
        "channels": sorted(images),
    }, indent=2) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("level", type=int, choices=range(4))
    parser.add_argument("output", type=Path)
    parser.add_argument("--asset", default="m01", choices=("gt-rc3", "c02", "m01", "endurance"))
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    args.output.mkdir(parents=True, exist_ok=True)
    bake(args.asset, args.level, args.output.resolve())


if __name__ == "__main__":
    main()
