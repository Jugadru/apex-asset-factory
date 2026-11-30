extends SceneTree

func _initialize() -> void:
    call_deferred("run")

func run() -> void:
    var args := OS.get_cmdline_user_args()
    if args.size()!=2:
        quit(1)
        return
    var state := GLTFState.new()
    var doc := GLTFDocument.new()
    # Generate MikkTSpace before ArrayMesh encoding. Existing TANGENT is honored.
    if doc.append_from_file(args[0],state,8)!=OK:
        quit(2)
        return
    var result: Array = []
    for entry in state.get_meshes():
        var mesh := entry.get_mesh()
        var surfaces: Array = []
        for s in range(mesh.get_surface_count()):
            var a := mesh.get_surface_arrays(s)
            var pos: PackedVector3Array = a[Mesh.ARRAY_VERTEX]
            var n: PackedVector3Array = a[Mesh.ARRAY_NORMAL]
            var uv: PackedVector2Array = a[Mesh.ARRAY_TEX_UV]
            var t: PackedFloat32Array = a[Mesh.ARRAY_TANGENT]
            var ids: PackedInt32Array = a[Mesh.ARRAY_INDEX]
            if pos.is_empty() or n.size()!=pos.size() or uv.size()!=pos.size() or t.size()!=4*pos.size() or ids.is_empty() or ids.size()%3!=0:
                quit(3)
                return
            var rows: Array = []
            for i in range(pos.size()):
                rows.append([pos[i].x,pos[i].y,pos[i].z,n[i].x,n[i].y,n[i].z,uv[i].x,uv[i].y,t[4*i],t[4*i+1],t[4*i+2],t[4*i+3]])
            surfaces.append({"rows":rows,"indices":Array(ids)})
        result.append(surfaces)
    var f := FileAccess.open(args[1],FileAccess.WRITE)
    if f==null:
        quit(4)
        return
    f.store_string(JSON.stringify(result,"",true,true))
    f.close()
    print("APEX_PREPACK_TANGENTS PASS")
    quit()
