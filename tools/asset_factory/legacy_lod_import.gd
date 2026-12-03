@tool
extends EditorScenePostImport

func _post_import(scene: Node) -> Object:
    var plan: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://legacy_lod_plan.json"))
    var seen := {}
    var count := 0
    for node in scene.find_children("*","MeshInstance3D",true,false):
        var mesh := node.mesh as ArrayMesh
        var surfaces: Array = mesh.get("_surfaces")
        for s in surfaces.size():
            var name := str(node.name)+"/"+str(s)
            var surface: Dictionary = surfaces[s]
            if not plan.has(name) or seen.has(name) or preload("res://legacy_lod_fingerprint.gd").of(surface) != plan[name].fingerprint:
                push_error("LOD source buffer mismatch: "+name)
                return null
            seen[name] = true
            var lods := []
            var width := int(surface.index_data.size()/float(surface.index_count))
            if width not in [2,4]:
                push_error("Unsupported LOD index width")
                return null
            for level in plan[name].levels:
                var data := PackedByteArray()
                data.resize(width * level.indices.size())
                for j in level.indices.size():
                    var idx := int(level.indices[j])
                    if idx < 0 or idx >= surface.vertex_count:
                        push_error("LOD index out of range")
                        return null
                    if width == 2:
                        data.encode_u16(j*width,idx)
                    else:
                        data.encode_u32(j*width,idx)
                lods.append(float(level.distance))
                lods.append(data)
                count += 1
            if lods.is_empty():
                surface.erase("lods")
            else:
                surface.lods = lods
        mesh.clear_surfaces()
        mesh.set("_surfaces",surfaces)
    if seen.size()!=plan.size():
        push_error("Incomplete LOD surface coverage")
        return null
    print("APEX_LEGACY_LOD_IMPORT ",count)
    return scene
