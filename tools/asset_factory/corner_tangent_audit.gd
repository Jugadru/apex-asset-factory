extends SceneTree

# Compare imported corners, independent of vertex numbering and triangle order.
# Exact float32 fingerprints are diagnostic; they are not a visual approval.
func _initialize() -> void:
    run.call_deferred()

func run() -> void:
    var scene := load("res://asset.glb") as PackedScene
    if scene == null:
        quit(1)
        return
    var car := scene.instantiate()
    root.add_child(car)
    var geometry := PackedStringArray()
    var tangent_rows := PackedStringArray()
    var vertices := 0
    var corners := 0
    for node in car.find_children("*", "MeshInstance3D", true, false):
        var mesh: Mesh = node.mesh
        if mesh == null:
            quit(1)
            return
        for surface in range(mesh.get_surface_count()):
            var arrays: Array = mesh.surface_get_arrays(surface)
            var p: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
            var n: PackedVector3Array = arrays[Mesh.ARRAY_NORMAL]
            var uv: PackedVector2Array = arrays[Mesh.ARRAY_TEX_UV]
            var t: PackedFloat32Array = arrays[Mesh.ARRAY_TANGENT]
            var ids: PackedInt32Array = arrays[Mesh.ARRAY_INDEX]
            if p.is_empty() or n.size() != p.size() or uv.size() != p.size() or t.size() != 4 * p.size() or ids.size() % 3 != 0:
                quit(1)
                return
            vertices += p.size()
            for i in ids:
                if i < 0 or i >= p.size():
                    quit(1)
                    return
                var attrs := PackedFloat32Array([p[i].x, p[i].y, p[i].z, n[i].x, n[i].y, n[i].z, uv[i].x, uv[i].y])
                var tangent := PackedFloat32Array([t[4*i], t[4*i+1], t[4*i+2], t[4*i+3]])
                for value in attrs:
                    if not is_finite(value):
                        quit(1)
                        return
                for value in tangent:
                    if not is_finite(value):
                        quit(1)
                        return
                var key := str(car.get_path_to(node)) + ":" + str(surface) + ":" + attrs.to_byte_array().hex_encode()
                geometry.append(key)
                tangent_rows.append(key + ":" + tangent.to_byte_array().hex_encode())
                corners += 1
    if corners == 0:
        quit(1)
        return
    geometry.sort()
    tangent_rows.sort()
    print("CORNER_AUDIT ", JSON.stringify({"vertices": vertices, "corners": corners, "geometry_uv0_sha256": "\n".join(geometry).sha256_text(), "geometry_uv0_tangent_sha256": "\n".join(tangent_rows).sha256_text()}))
    quit()
