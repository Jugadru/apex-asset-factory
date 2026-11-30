"""Re-export an editable source into a fresh scratch GLB."""
import argparse
from pathlib import Path
import sys

import bpy


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    if args.output.exists():
        raise FileExistsError(args.output)
    bpy.ops.object.select_all(action="DESELECT")
    objects = [obj for obj in bpy.context.scene.objects
               if obj.type in {"EMPTY", "MESH"} and obj.name != "Studio Floor"]
    for obj in objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]
    bpy.ops.export_scene.gltf(filepath=str(args.output), export_format="GLB",
                              use_selection=True, export_tangents=True, export_texcoords=True,
                              export_yup=True, export_apply=False)


if __name__ == "__main__":
    main()
