extends SceneTree
# Same parsed mesh arrays for baseline and protected candidates. Diagnostic only.

func _initialize() -> void:
    run.call_deferred()

func bad(ids: PackedInt32Array, arrays: Array) -> int:
    var p: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
    var uv: PackedVector2Array = arrays[Mesh.ARRAY_TEX_UV]
    var uv2: PackedVector2Array = arrays[Mesh.ARRAY_TEX_UV2] if arrays[Mesh.ARRAY_TEX_UV2] != null else PackedVector2Array()
    var result := 0
    if ids.is_empty() or ids.size() % 3 != 0 or p.size() != uv.size():
        return 1
    for i in range(0,ids.size(),3):
        var a := ids[i]
        var b := ids[i+1]
        var c := ids[i+2]
        if mini(a,mini(b,c)) < 0 or maxi(a,maxi(b,c)) >= p.size():
            return 1
        if (p[b]-p[a]).cross(p[c]-p[a]).length_squared() == 0.0 or absf((uv[b]-uv[a]).cross(uv[c]-uv[a])) <= 1e-12:
            result += 1
        elif not uv2.is_empty() and absf((uv2[b]-uv2[a]).cross(uv2[c]-uv2[a])) <= 1e-12:
            result += 1
    return result

func vec3_rows(values: PackedVector3Array) -> Array:
    var rows := []
    for v in values:
        rows.append([v.x,v.y,v.z])
    return rows

func vec2_rows(values: PackedVector2Array) -> Array:
    var rows := []
    for v in values:
        rows.append([v.x,v.y])
    return rows

func verify_level(arrays: Array, ids: PackedInt32Array, distance: float, material: Material) -> bool:
    if bad(ids,arrays) != 0 or ids.size() >= arrays[Mesh.ARRAY_INDEX].size():
        return false
    var control := ArrayMesh.new()
    control.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES,arrays)
    control.surface_set_material(0,material)
    var candidate := ArrayMesh.new()
    candidate.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES,arrays,[],{distance:ids})
    candidate.surface_set_material(0,material)
    var readback := candidate.surface_get_arrays(0)
    if readback != control.surface_get_arrays(0) or candidate.surface_get_material(0) != control.surface_get_material(0):
        return false
    var raw := RenderingServer.mesh_get_surface(candidate.get_rid(),0)
    if raw.lods.size() != 1:
        return false
    var width := roundi(float(raw.index_data.size()) / raw.index_count)
    if width not in [2,4]:
        return false
    var bytes: PackedByteArray = raw.lods[0].index_data
    if bytes.size() % width != 0:
        return false
    var observed := PackedInt32Array()
    for offset in range(0,bytes.size(),width):
        observed.append(bytes.decode_u16(offset) if width == 2 else bytes.decode_u32(offset))
    return observed == ids and bad(observed,readback) == 0 and is_equal_approx(float(raw.lods[0].edge_length),distance)

func run() -> void:
    var args := OS.get_cmdline_user_args()
    if args.size() != 2 or args[0] not in ["extract","verify"]:
        quit(2)
        return
    var doc := GLTFDocument.new()
    doc.texture_map_mode = GLTFDocument.TEXTURE_MAP_MODE_DO_NOT_REMAP
    var state := GLTFState.new()
    state.handle_binary_image = GLTFState.HANDLE_BINARY_IMAGE_MODE_EMBED_AS_UNCOMPRESSED
    if doc.append_from_file(ProjectSettings.globalize_path("res://asset.glb"),state,8 | 64) != OK:
        quit(3)
        return
    var rows := []
    var levels := 0
    var verified := 0
    var errors := []
    var proposed := {}
    if args[0] == "verify":
        var parsed: Variant = JSON.parse_string(FileAccess.get_file_as_string(args[1]))
        if not parsed is Dictionary:
            quit(4)
            return
        proposed = parsed
    var meshes := state.get_meshes()
    for m in range(meshes.size()):
        var mesh: ImporterMesh = meshes[m].get_mesh()
        mesh.generate_lods(20.0,0.0,[])
        for s in range(mesh.get_surface_count()):
            var arrays := mesh.get_surface_arrays(s)
            var key := "%d:%d" % [m,s]
            var targets := []
            for l in range(mesh.get_surface_lod_count(s)):
                var ids := mesh.get_surface_lod_indices(s,l)
                targets.append({"level":l,"target":int(ids.size()/3.0),"distance":mesh.get_surface_lod_size(s,l),"stock_bad":bad(ids,arrays),"stock_indices":Array(ids)})
            levels += targets.size()
            if targets.is_empty():
                continue
            if args[0] == "extract":
                var uv2: Array = []
                if arrays[Mesh.ARRAY_TEX_UV2] != null:
                    uv2 = vec2_rows(arrays[Mesh.ARRAY_TEX_UV2])
                rows.append({"key":key,"positions":vec3_rows(arrays[Mesh.ARRAY_VERTEX]),
                    "uv":vec2_rows(arrays[Mesh.ARRAY_TEX_UV]),"uv2":uv2,
                    "indices":Array(arrays[Mesh.ARRAY_INDEX]),"targets":targets})
            else:
                var entries: Array = proposed.get(key,[])
                var seen := {}
                for entry in entries:
                    var l := int(entry.level)
                    if l < 0 or l >= targets.size() or seen.has(l):
                        errors.append(key + ": bad/duplicate level")
                        continue
                    seen[l] = true
                    var ids := PackedInt32Array(entry.indices)
                    if ids.size() != int(targets[l].target)*3 or not verify_level(arrays,ids,float(targets[l].distance),mesh.get_surface_material(s)):
                        errors.append(key + ":" + str(l))
                    else:
                        verified += 1
                proposed.erase(key)
    if args[0] == "extract":
        var file := FileAccess.open(args[1],FileAccess.WRITE)
        if file == null:
            quit(5)
            return
        file.store_string(JSON.stringify(rows))
        file.close()
    else:
        if not proposed.is_empty():
            errors.append("unknown surface keys")
    print("APEX_UV_GUARD_PROBE ",JSON.stringify({"mode":args[0],"stock_unique_levels":levels,"verified":verified,"errors":errors}))
    quit(0 if errors.is_empty() else 1)
