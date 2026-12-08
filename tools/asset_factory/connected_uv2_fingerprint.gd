extends SceneTree
# Compare stored surface buffers and bound texture payloads after reopening.
# Exact route-local resource identity; no claim of all-view visual equivalence.
func _initialize() -> void:
    run.call_deferred()

func digest_bytes(data: PackedByteArray) -> String:
    var h := HashingContext.new()
    h.start(HashingContext.HASH_SHA256)
    if not data.is_empty():
        h.update(data)
    return h.finish().hex_encode()

func texture_signature(texture: Texture2D) -> Dictionary:
    var img := texture.get_image()
    if img == null or img.is_empty():
        return {}
    var bytes := img.get_data()
    return {"size":[img.get_width(),img.get_height()],"format":img.get_format(),
            "mipmaps":img.has_mipmaps(),"bytes":bytes.size(),"sha256":digest_bytes(bytes)}

func run() -> void:
    var args := OS.get_cmdline_user_args()
    if args.size() != 2 or args[0] not in ["asset.glb","asset.scn"]:
        quit(2)
        return
    if args[0] == "asset.scn" and not ResourceLoader.get_dependencies("res://asset.scn").is_empty():
        quit(11)
        return
    var packed := ResourceLoader.load("res://" + args[0]) as PackedScene
    if packed == null:
        quit(3)
        return
    var car := packed.instantiate() as Node3D
    if car == null:
        quit(3)
        return
    root.add_child(car)
    var meshes := car.find_children("*","MeshInstance3D",true,false)
    var result := {}
    var cache := {}
    for node in meshes:
        var part := node as MeshInstance3D
        if part.mesh == null:
            quit(4)
            return
        var path := str(car.get_path_to(part))
        if result.has(path):
            quit(4)
            return
        var surfaces := []
        for i in range(part.mesh.get_surface_count()):
            var raw := RenderingServer.mesh_get_surface(part.mesh.get_rid(),i)
            if not raw.get("lods",[]).is_empty() or int(raw.get("index_count",0)) <= 0:
                quit(5)
                return
            var buffers := {}
            for key in ["vertex_data","attribute_data","skin_data","index_data"]:
                var data: PackedByteArray = raw.get(key,PackedByteArray())
                buffers[key] = {"bytes":data.size(),"sha256":digest_bytes(data)}
            if buffers["vertex_data"]["bytes"] == 0 or buffers["index_data"]["bytes"] == 0:
                quit(5)
                return
            var mat := part.get_active_material(i) as BaseMaterial3D
            if mat == null:
                quit(6)
                return
            var bindings := {}
            for prop in mat.get_property_list():
                if int(prop.type) != TYPE_OBJECT:
                    continue
                var name := String(prop.name)
                var value: Variant = mat.get(name)
                if not value is Texture2D:
                    continue
                var id: int = value.get_instance_id()
                if not cache.has(id):
                    cache[id] = texture_signature(value)
                if cache[id].is_empty():
                    quit(7)
                    return
                bindings[name] = cache[id]
            if not bindings.has("albedo_texture") or not bindings.has("normal_texture") or not bindings.has("roughness_texture") or not bindings.has("metallic_texture"):
                quit(8)
                return
            var arrays := part.mesh.surface_get_arrays(i)
            var uv2: PackedVector2Array = arrays[Mesh.ARRAY_TEX_UV2]
            var tangents: PackedFloat32Array = arrays[Mesh.ARRAY_TANGENT]
            if uv2.size() != int(raw["vertex_count"]) or tangents.size() != uv2.size()*4:
                quit(12)
                return
            surfaces.append({"uv2_sha256":digest_bytes(var_to_bytes(uv2)),"tangents_sha256":digest_bytes(var_to_bytes(tangents)),"format":str(raw["format"]),"vertex_count":raw["vertex_count"],
                             "index_count":raw["index_count"],"primitive":raw["primitive"],
                             "buffers":buffers,"material":mat.resource_name,"textures":bindings,
                             "positions_sha256":digest_bytes(var_to_bytes(part.mesh.surface_get_arrays(i)[Mesh.ARRAY_VERTEX]))})
        result[path] = {"transform_sha256":digest_bytes(var_to_bytes(part.transform)),
                        "global_transform_sha256":digest_bytes(var_to_bytes(part.global_transform)),
                        "surfaces":surfaces}
    if result.is_empty() or cache.is_empty():
        quit(9)
        return
    var file := FileAccess.open(args[1],FileAccess.WRITE)
    if file == null:
        quit(10)
        return
    file.store_string(JSON.stringify({"meshes":result,"unique_textures":cache.size()}, "", true))
    file.close()
    print("APEX_COMPAT_FINGERPRINT ",JSON.stringify({"meshes":result.size(),"textures":cache.size()}))
    quit(0)
