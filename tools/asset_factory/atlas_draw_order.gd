extends SceneTree
func _initialize() -> void:
    var car = load("res://asset.glb").instantiate()
    var result := {}
    for node in car.find_children("*","MeshInstance3D",true,false):
        var surfaces := []
        for i in node.mesh.get_surface_count():
            var a = node.mesh.surface_get_arrays(i)
            var corners := []
            for idx in a[Mesh.ARRAY_INDEX]:
                var p = a[Mesh.ARRAY_VERTEX][idx]
                var uv = a[Mesh.ARRAY_TEX_UV][idx]
                corners.append([p.x,p.y,p.z,uv.x,uv.y])
            surfaces.append(corners)
        result[str(node.name)] = surfaces
    var f=FileAccess.open(OS.get_cmdline_user_args()[0],FileAccess.WRITE)
    f.store_string(JSON.stringify(result,"",true,true))
    car.free()
    quit()
