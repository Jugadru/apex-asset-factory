extends SceneTree

func _initialize() -> void:
    run.call_deferred()

func run() -> void:
    var scene := load("res://asset.glb") as PackedScene
    if scene == null:
        quit(1)
        return
    var car := scene.instantiate()
    root.add_child(car)
    var stats := {"triangles": 0, "lod_levels": 0, "lod_triangles": 0,
        "base_uv0_degenerate": 0, "lod_uv0_degenerate": 0, "mesh_buffer_bytes": 0,
        "lod_index_bytes": 0, "vertices": 0}
    for instance in car.find_children("*", "MeshInstance3D", true, false):
        var mesh: Mesh = instance.mesh
        for index in range(mesh.get_surface_count()):
            var raw := RenderingServer.mesh_get_surface(mesh.get_rid(), index)
            var arrays := mesh.surface_get_arrays(index)
            var uv: PackedVector2Array = arrays[Mesh.ARRAY_TEX_UV]
            var indices: PackedInt32Array = arrays[Mesh.ARRAY_INDEX]
            stats.vertices += raw.vertex_count
            stats.triangles += int(indices.size() / 3.0)
            stats.base_uv0_degenerate += degenerate(indices, uv)
            for key in ["vertex_data", "attribute_data", "skin_data", "index_data"]:
                stats.mesh_buffer_bytes += raw.get(key, PackedByteArray()).size()
            var width := roundi(float(raw.index_data.size()) / raw.index_count)
            for lod in raw.get("lods", []):
                var data: PackedByteArray = lod.index_data
                var ids := PackedInt32Array()
                for offset in range(0, data.size(), width):
                    ids.append(data.decode_u16(offset) if width == 2 else data.decode_u32(offset))
                stats.lod_levels += 1
                stats.lod_triangles += int(ids.size() / 3.0)
                stats.lod_uv0_degenerate += degenerate(ids, uv)
                stats.lod_index_bytes += data.size()
                stats.mesh_buffer_bytes += data.size()
    print("MESH_AUDIT ", JSON.stringify(stats))
    quit()

func degenerate(indices: PackedInt32Array, uv: PackedVector2Array) -> int:
    var count := 0
    for i in range(0, indices.size(), 3):
        var a := uv[indices[i]]
        var b := uv[indices[i + 1]]
        var c := uv[indices[i + 2]]
        if absf((b - a).cross(c - a)) <= 1e-12:
            count += 1
    return count
