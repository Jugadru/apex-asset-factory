extends "res://authored_camera.gd"

func load_portable() -> Node3D:
    return preload("res://legacy_gltf_loader.gd").load_car(ProjectSettings.globalize_path("res://asset.glb")) as Node3D
