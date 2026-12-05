extends SceneTree
## Diagnostic only. Audit exactly the same GLB before and after editor packing.

func _initialize() -> void:
    call_deferred("run")

func measure(ids: PackedInt32Array, uv: PackedVector2Array, vertices: PackedVector3Array, base: Dictionary) -> Dictionary:
    assert(ids.size() % 3 == 0)
    var result := {"triangles": ids.size() / 3, "native_uv_degenerate": 0,
        "double_uv_degenerate": 0, "exact_uv_zero": 0, "geometry_zero": 0,
        "new_index_triplets": 0, "examples": []}
    for i in range(0, ids.size(), 3):
        var a := ids[i]
        var b := ids[i + 1]
        var c := ids[i + 2]
        assert(a >= 0 and b >= 0 and c >= 0 and a < uv.size() and b < uv.size() and c < uv.size())
        assert(a < vertices.size() and b < vertices.size() and c < vertices.size())
        var native := absf((uv[b] - uv[a]).cross(uv[c] - uv[a]))
        var ax: float = float(uv[b].x) - float(uv[a].x)
        var ay: float = float(uv[b].y) - float(uv[a].y)
        var bx: float = float(uv[c].x) - float(uv[a].x)
        var by: float = float(uv[c].y) - float(uv[a].y)
        var area: float = absf(ax * by - ay * bx)
        var geo := (vertices[b] - vertices[a]).cross(vertices[c] - vertices[a]).length_squared()
        var key: Array[int] = [a,b,c]
        key.sort()
        var is_new := not base.has(Vector3i(key[0], key[1], key[2]))
        if is_new:
            result.new_index_triplets += 1
        if area <= 1e-12:
            result.double_uv_degenerate += 1
        if area == 0.0:
            result.exact_uv_zero += 1
        if geo == 0.0:
            result.geometry_zero += 1
        if native <= 1e-12:
            result.native_uv_degenerate += 1
            if result.examples.size() < 2:
                result.examples.append({"indices":[a,b,c], "uv":[[uv[a].x,uv[a].y],[uv[b].x,uv[b].y],[uv[c].x,uv[c].y]],
                    "double_area":area, "geometry_cross_squared":geo, "new_triplet":is_new})
    return result

func surface_row(path: String, surface: int, arrays: Array, lods: Array) -> Dictionary:
    var uv: PackedVector2Array = arrays[Mesh.ARRAY_TEX_UV]
    var vertices: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
    var ids: PackedInt32Array = arrays[Mesh.ARRAY_INDEX]
    assert(uv.size() == vertices.size() and ids.size() > 0)
    var base := {}
    for i in range(0, ids.size(), 3):
        var key: Array[int] = [ids[i],ids[i+1],ids[i+2]]
        key.sort()
        base[Vector3i(key[0],key[1],key[2])] = true
    var row := {"node":path, "surface":surface, "base":measure(ids,uv,vertices,base), "lods":[]}
    for lod in lods:
        row.lods.append(measure(lod,uv,vertices,base))
    return row

func run() -> void:
    var mode := OS.get_cmdline_user_args()[0]
    var scene: Node
    var rows := []
    if mode == "prepack":
        var doc := GLTFDocument.new()
        doc.texture_map_mode = GLTFDocument.TEXTURE_MAP_MODE_DO_NOT_REMAP
        var state := GLTFState.new()
        state.handle_binary_image = GLTFState.HANDLE_BINARY_IMAGE_MODE_EMBED_AS_UNCOMPRESSED
        if doc.append_from_file(ProjectSettings.globalize_path("res://asset.glb"), state, 8 | 64) != OK:
            quit(2)
            return
        # Read parsed resources before generating any scene or RenderingServer mesh.
        # The GLTFState retains node-to-mesh references (including instances).
        var meshes := state.get_meshes()
        var nodes := state.get_nodes()
        var seen := {}
        var angle := 20.0
        if OS.get_cmdline_user_args().size() == 2:
            angle = OS.get_cmdline_user_args()[1].to_float()
        if angle not in [5.0, 20.0, 45.0]:
            quit(7)
            return
        for n in range(nodes.size()):
            var index: int = nodes[n].get_mesh()
            if index < 0:
                continue
            if index >= meshes.size():
                quit(3)
                return
            var mesh: ImporterMesh = meshes[index].get_mesh()
            if mesh == null:
                quit(3)
                return
            if not seen.has(index):
                mesh.generate_lods(angle, 0.0, [])
                seen[index] = true
            for surface in range(mesh.get_surface_count()):
                var lods := []
                for l in range(mesh.get_surface_lod_count(surface)):
                    lods.append(mesh.get_surface_lod_indices(surface,l))
                var label := "%s [node %d, mesh %d]" % [nodes[n].resource_name,n,index]
                rows.append(surface_row(label,surface,mesh.get_surface_arrays(surface),lods))
    elif mode == "packed":
        var packed := load("res://asset.glb") as PackedScene
        if packed == null:
            quit(4)
            return
        scene = packed.instantiate()
        for item in scene.find_children("*", "MeshInstance3D", true, false):
            var node := item as MeshInstance3D
            var mesh := node.mesh
            for s in range(mesh.get_surface_count()):
                var raw := RenderingServer.mesh_get_surface(mesh.get_rid(),s)
                var width := roundi(float(raw.index_data.size()) / raw.index_count)
                assert(width == 2 or width == 4)
                var lods := []
                for lod in raw.get("lods",[]):
                    var data: PackedByteArray = lod.index_data
                    var ids := PackedInt32Array()
                    assert(data.size() % width == 0)
                    for offset in range(0,data.size(),width):
                        ids.append(data.decode_u16(offset) if width == 2 else data.decode_u32(offset))
                    lods.append(ids)
                rows.append(surface_row(str(scene.get_path_to(node)),s,mesh.surface_get_arrays(s),lods))
    else:
        quit(5)
        return
    if rows.is_empty():
        quit(6)
        return
    if scene != null:
        scene.free()
    print("APEX_LOD_CAUSAL ",JSON.stringify({"mode":mode,"surfaces":rows}))
    quit(0)
