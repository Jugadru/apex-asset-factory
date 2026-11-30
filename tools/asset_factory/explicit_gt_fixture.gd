extends SceneTree
const Controller = preload("res://explicit_lod_controller.gd")
const WHEELS = ["Wheel_L_F","Wheel_L_R","Wheel_R_F","Wheel_R_R"]

func _initialize() -> void:
    call_deferred("run")

func fail(message: String) -> void:
    printerr("GT_EXPLICIT_FAIL ",message)
    quit(1)

func run() -> void:
    var controller := Controller.new()
    root.add_child(controller)
    var totals: Array[int] = []
    var autos: Array[int] = []
    var ref_pivots := {}
    var ref_materials := {}
    for i in range(3):
        var packed := load("res://lod%d.glb" % i) as PackedScene
        if packed == null:
            fail("load")
            return
        var car := packed.instantiate() as Node3D
        car.name = "LOD%d" % i
        controller.add_child(car)
        var pivots := {}
        for wheel in WHEELS:
            var nodes := car.find_children(wheel,"Node3D",true,false)
            if nodes.size() != 1:
                fail("wheel coverage "+wheel)
                return
            var node := nodes[0] as Node3D
            pivots[wheel] = controller.global_transform.affine_inverse() * node.global_transform
            if i > 0 and not pivots[wheel].is_equal_approx(ref_pivots[wheel]):
                fail("world wheel pivot drift "+wheel)
                return
        var materials := {}
        var count := 0
        var auto := 0
        for item in car.find_children("*","MeshInstance3D",true,false):
            var mesh := item as MeshInstance3D
            if mesh.mesh == null:
                fail("mesh missing")
                return
            for s in range(mesh.mesh.get_surface_count()):
                var raw := RenderingServer.mesh_get_surface(mesh.mesh.get_rid(),s)
                auto += raw.get("lods",[]).size()
                var arrays := mesh.mesh.surface_get_arrays(s)
                var ids: PackedInt32Array = arrays[Mesh.ARRAY_INDEX]
                var pos: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
                var normals: PackedVector3Array = arrays[Mesh.ARRAY_NORMAL]
                var uv0: PackedVector2Array = arrays[Mesh.ARRAY_TEX_UV]
                var uv2: PackedVector2Array = arrays[Mesh.ARRAY_TEX_UV2]
                var tangents: PackedFloat32Array = arrays[Mesh.ARRAY_TANGENT]
                if ids.is_empty() or ids.size()%3 != 0 or normals.size()!=pos.size() or uv0.size()!=pos.size() or uv2.size()!=pos.size() or tangents.size()!=4*pos.size():
                    fail("array coverage")
                    return
                for j in range(pos.size()):
                    var t := Vector3(tangents[4*j],tangents[4*j+1],tangents[4*j+2])
                    if not t.is_finite() or absf(t.length()-1.0)>.005 or absf(t.dot(normals[j]))>.005 or absf(absf(tangents[4*j+3])-1.0)>.005:
                        fail("tangent regression")
                        return
                for j in range(0,ids.size(),3):
                    var a := ids[j]
                    var b := ids[j+1]
                    var c := ids[j+2]
                    if absf((uv0[b]-uv0[a]).cross(uv0[c]-uv0[a]))<=1e-12:
                        fail("UV0 regression")
                        return
                    var area := absf((uv2[b]-uv2[a]).cross(uv2[c]-uv2[a]))
                    var edge := maxf(uv2[a].distance_to(uv2[b]),maxf(uv2[b].distance_to(uv2[c]),uv2[c].distance_to(uv2[a])))
                    if edge<=0.0 or area*2048.0/edge<1.0:
                        fail("UV2 subpixel regression")
                        return
                count += int(ids.size()/3.0)
                var mat := mesh.get_active_material(s) as BaseMaterial3D
                if mat == null or mat.albedo_texture == null or mat.normal_texture == null or mat.roughness_texture == null or mat.metallic_texture == null:
                    fail("PBR interface")
                    return
                materials[mat.resource_name] = true
        if i == 0:
            ref_pivots=pivots
            ref_materials=materials
        elif materials != ref_materials:
            fail("material set drift")
            return
        totals.append(count)
        autos.append(auto)
        car.visible=false
    if controller.configure():
        fail("incomplete four-level bundle accepted")
        return
    print("APEX_GT_EXPLICIT_NATIVE ",JSON.stringify({"triangles":totals,"automatic_lods":autos,"wheel_world_pivots":"PASS","material_interfaces":"PASS","native_uv_tangents":"PASS","missing_lod3_rejected":true}))
    quit()
