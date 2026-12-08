extends SceneTree

func _initialize():
    var car = load("res://asset.glb").instantiate()
    var output := {}
    for node in car.find_children("*", "MeshInstance3D", true, false):
        for s in node.mesh.get_surface_count():
            var raw := RenderingServer.mesh_get_surface(node.mesh.get_rid(), s)
            var arrays: Array = node.mesh.surface_get_arrays(s)
            var points := []
            var attributes := []
            for i in raw.vertex_count:
                var p: Vector3 = arrays[Mesh.ARRAY_VERTEX][i]
                var n: Vector3 = arrays[Mesh.ARRAY_NORMAL][i]
                var uv: Vector2 = arrays[Mesh.ARRAY_TEX_UV][i]
                points.append_array([p.x,p.y,p.z])
                attributes.append_array([n.x,n.y,n.z,uv.x,uv.y,arrays[Mesh.ARRAY_TANGENT][4*i+3]])
            var levels := []
            var packed: Array = node.mesh.get("_surfaces")[s].get("lods", [])
            var width := int(raw.index_data.size() / float(raw.index_count))
            for j in range(0,packed.size(),2):
                var bytes: PackedByteArray = packed[j+1]
                var ids := []
                for k in range(0,bytes.size(),width):
                    ids.append(bytes.decode_u16(k) if width==2 else bytes.decode_u32(k))
                levels.append({"distance":packed[j],"indices":ids})
            output[str(node.name)+"/"+str(s)] = {"positions":points,"attributes":attributes,
                "indices":Array(arrays[Mesh.ARRAY_INDEX]),"levels":levels,
                "fingerprint":preload("res://legacy_lod_fingerprint.gd").of(node.mesh.get("_surfaces")[s])}
    var f=FileAccess.open(OS.get_cmdline_user_args()[0],FileAccess.WRITE)
    f.store_string(JSON.stringify(output,"",true,true))
    car.free()
    quit()
