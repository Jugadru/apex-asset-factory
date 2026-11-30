extends SceneTree
const Order = preload("res://native_index_order.gd")

func _initialize() -> void:
    call_deferred("run")

func fail(message: String) -> void:
    printerr("APEX_PERSIST_ORDER_FAIL ",message)
    quit(1)

func fingerprint(car: Node3D) -> Dictionary:
    var result := {}
    for item in car.find_children("*","MeshInstance3D",true,false):
        var mesh := item as MeshInstance3D
        var path := str(car.get_path_to(mesh))
        if mesh.mesh==null or result.has(path):
            return {}
        var surfaces: Array = []
        for s in range(mesh.mesh.get_surface_count()):
            var raw := RenderingServer.mesh_get_surface(mesh.mesh.get_rid(),s)
            # Hash each packed buffer individually; do not hash process-local RIDs.
            var hashes := {}
            for key in ["vertex_data","attribute_data","skin_data","index_data"]:
                var data: PackedByteArray=raw.get(key,PackedByteArray())
                var context := HashingContext.new()
                context.start(HashingContext.HASH_SHA256)
                if not data.is_empty():
                    context.update(data)
                hashes[key]=context.finish().hex_encode()
            var mat := mesh.get_active_material(s) as BaseMaterial3D
            if mat==null:
                return {}
            var tex_hashes := []
            for tex in [mat.albedo_texture,mat.normal_texture,mat.roughness_texture,mat.metallic_texture]:
                if tex==null:
                    return {}
                var image: Image=tex.get_image()
                if image==null or image.is_empty():
                    return {}
                var ctx := HashingContext.new()
                ctx.start(HashingContext.HASH_SHA256)
                ctx.update(image.get_data())
                tex_hashes.append([image.get_width(),image.get_height(),image.get_format(),image.has_mipmaps(),ctx.finish().hex_encode()])
            surfaces.append({"buffers":hashes,"format":raw["format"],"vertex_count":raw["vertex_count"],
                "index_count":raw["index_count"],"lods":raw.get("lods",[]).size(),
                "material":mat.resource_name,"textures":tex_hashes,
                "normal_enabled":mat.normal_enabled,"roughness_channel":mat.roughness_texture_channel,
                "metallic_channel":mat.metallic_texture_channel,"aabb":str(mesh.mesh.surface_get_arrays(s)[Mesh.ARRAY_VERTEX].size())})
        result[path]={"transform":str(mesh.transform),"surfaces":surfaces}
    return result

func run() -> void:
    var args := OS.get_cmdline_user_args()
    if args.size()!=1:
        fail("mode")
        return
    var mode := args[0]
    var asset_path := "res://asset.glb" if mode=="save" else "res://ordered.scn"
    var packed := load(asset_path) as PackedScene
    if packed==null:
        fail("scene load")
        return
    var car := packed.instantiate() as Node3D
    root.add_child(car)
    if mode=="save":
        var ref_scene := load("res://reference.glb") as PackedScene
        if ref_scene==null:
            fail("reference load")
            return
        var reference := ref_scene.instantiate() as Node3D
        var audit := Order.new()
        var ok := audit.apply(car,reference,true)
        reference.free()
        if not ok:
            fail(audit.error)
            return
        var before := fingerprint(car)
        if before.is_empty() or audit.mismatched_attributes!=0 or audit.matched_triangles<=0:
            fail("incomplete fingerprint")
            return
        for path in before:
            for surface in before[path]["surfaces"]:
                if surface["lods"]!=0:
                    fail("unexpected auto LOD in explicit scene")
                    return
        # Repack the instantiated scene; retain all original owned children.
        var output := PackedScene.new()
        if output.pack(car)!=OK or ResourceSaver.save(output,"res://ordered.scn",ResourceSaver.FLAG_BUNDLE_RESOURCES)!=OK:
            fail("save scene")
            return
        var f := FileAccess.open("res://ordered-fingerprint.json",FileAccess.WRITE)
        if f==null:
            fail("fingerprint output")
            return
        f.store_string(JSON.stringify(before,"",true,true))
        f.close()
        print("APEX_PERSIST_ORDER ",JSON.stringify({"status":"SAVED","triangles":audit.matched_triangles,"changed_surfaces":audit.changed_surfaces,"meshes":before.size()}))
    elif mode=="verify":
        var current := fingerprint(car)
        var expected = JSON.parse_string(FileAccess.get_file_as_string("res://ordered-fingerprint.json"))
        if current.is_empty() or expected==null or current!=expected:
            fail("fresh process fingerprint mismatch")
            return
        print("APEX_PERSIST_ORDER ",JSON.stringify({"status":"RELOAD_PASS","meshes":current.size()}))
    else:
        fail("unknown mode")
        return
    quit()
