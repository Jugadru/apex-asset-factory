"""Create Blender review sources with the delivered bake bound to UV2."""
import argparse
from pathlib import Path
import sys

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build import image_node


def review(bakes, output, asset, level, render):
    stem = f"apex-{asset}-lod{level}"
    atlases = {}
    for channel in ("albedo", "normal", "orm", "emissive"):
        image = bpy.data.images.load(str(bakes / f"{stem}-{channel}.png"))
        if channel in {"normal", "orm"}:
            image.colorspace_settings.name = "Non-Color"
        image.pack()
        atlases[channel] = image

    material = bpy.data.materials.new("UV2 PBR Bake Review")
    material.use_backface_culling = True
    tree = material.node_tree
    bsdf = tree.nodes.get("Principled BSDF")
    textures = {key: image_node(tree, image, "UV2") for key, image in atlases.items()}
    tree.links.new(textures["albedo"].outputs["Color"], bsdf.inputs["Base Color"])
    tree.links.new(textures["emissive"].outputs["Color"], bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = 1.0
    normal = tree.nodes.new("ShaderNodeNormalMap")
    normal.uv_map = "UV2"
    tree.links.new(textures["normal"].outputs["Color"], normal.inputs["Color"])
    tree.links.new(normal.outputs["Normal"], bsdf.inputs["Normal"])
    orm = tree.nodes.new("ShaderNodeSeparateColor")
    tree.links.new(textures["orm"].outputs["Color"], orm.inputs["Color"])
    tree.links.new(orm.outputs["Green"], bsdf.inputs["Roughness"])
    tree.links.new(orm.outputs["Blue"], bsdf.inputs["Metallic"])
    gltf = bpy.data.node_groups.new("glTF Material Output", "ShaderNodeTree")
    gltf.interface.new_socket(name="Occlusion", in_out="INPUT", socket_type="NodeSocketFloat")
    group = tree.nodes.new("ShaderNodeGroup")
    group.node_tree = gltf
    tree.links.new(orm.outputs["Red"], group.inputs["Occlusion"])

    for obj in bpy.context.scene.objects:
        if obj.type == "MESH" and "UV2" in obj.data.uv_layers:
            for slot in obj.material_slots:
                slot.material = material

    output.mkdir(parents=True, exist_ok=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(output / f"{stem}-pbr-review.blend"))
    if render:
        scene = bpy.context.scene
        scene.cycles.samples = 16
        for direction, camera in (("front", "Front Three Quarter"), ("rear", "Rear Three Quarter")):
            scene.camera = bpy.data.objects[camera]
            scene.render.filepath = str(output / f"{stem}-pbr-{direction}.png")
            bpy.ops.render.render(write_still=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bakes", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("asset")
    parser.add_argument("level", type=int, choices=range(4))
    parser.add_argument("--render", action="store_true")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    review(args.bakes.resolve(), args.output.resolve(), args.asset, args.level, args.render)


if __name__ == "__main__":
    main()
