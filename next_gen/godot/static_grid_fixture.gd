extends SceneTree
const Batch = preload("res://static_grid_batch.gd")
const Inventory = preload("res://batch_inventory.gd")

func _initialize() -> void:
    call_deferred("run")

func fail(reason: String) -> void:
    printerr("APEX_STATIC_BATCH_FAIL ",reason)
    quit(1)

func measure() -> Dictionary:
    var calls: Array[int]=[]
    var prims: Array[int]=[]
    for i in range(20):
        await RenderingServer.frame_post_draw
        if i>=10:
            calls.append(int(Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME)))
            prims.append(int(Performance.get_monitor(Performance.RENDER_TOTAL_PRIMITIVES_IN_FRAME)))
    calls.sort()
    prims.sort()
    return {"draw_calls":calls[5],"primitives":prims[5]}

func run() -> void:
    var grid := Node3D.new()
    root.add_child(grid)
    var material := StandardMaterial3D.new()
    material.shading_mode=BaseMaterial3D.SHADING_MODE_UNSHADED
    material.albedo_color=Color(.3,.6,.8)
    var primitive := BoxMesh.new()
    var mesh := ArrayMesh.new()
    mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES,primitive.get_mesh_arrays())
    mesh.surface_set_material(0,material)
    var parts: Array[MeshInstance3D]=[]
    for i in range(40):
        var part := MeshInstance3D.new()
        part.mesh=mesh
        part.cast_shadow=GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
        part.gi_mode=GeometryInstance3D.GI_MODE_DISABLED
        grid.add_child(part)
        part.position=Vector3((i%8-3.5)*2.0,0,(floori(i/8.0)-2)*2.0)
        parts.append(part)
    var camera := Camera3D.new()
    root.add_child(camera)
    camera.position=Vector3(0,20,0)
    camera.look_at(Vector3.ZERO,Vector3.BACK)
    camera.projection=Camera3D.PROJECTION_ORTHOGONAL
    camera.size=14
    camera.current=true
    var optimizer := Batch.new()
    # Negative controls must not change visibility or create a batch.
    parts[0].mesh=primitive
    if optimizer.begin(grid,parts) or optimizer.error!="only one-surface rigid ArrayMesh resources":
        fail("unsupported PrimitiveMesh was not explicitly rejected")
        return
    parts[0].mesh=mesh
    parts[0].scale=Vector3(2.0,1.0,1.0)
    if optimizer.begin(grid,parts):
        fail("nonrigid scale accepted")
        return
    parts[0].scale=Vector3.ONE
    parts[0].cast_shadow=GeometryInstance3D.SHADOW_CASTING_SETTING_ON
    if optimizer.begin(grid,parts):
        fail("shadow-enabled instance accepted")
        return
    parts[0].cast_shadow=GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
    var invalid: Array[MeshInstance3D]=[parts[0],parts[0]]
    if optimizer.begin(grid,invalid):
        fail("duplicate accepted")
        return
    parts[0].material_override=material
    if optimizer.begin(grid,parts):
        fail("override accepted")
        return
    parts[0].material_override=null
    for part in parts:
        if not part.visible:
            fail("negative control changed visibility")
            return
    var inventory_vehicles: Array[Node3D]=[grid]
    var inventory := Inventory.new().scan(inventory_vehicles,{})
    if inventory["technical_candidates"]!=40 or inventory["shared_group_sizes"]!=[40] or inventory["theoretical_single_pass_submission_savings"]!=39:
        fail("inventory accounting "+JSON.stringify(inventory))
        return
    parts[0].name="Wheel_L_F"
    parts[1].name="DRS_Flap"
    parts[2].name="BodyShell"
    var protected := Inventory.new().scan(inventory_vehicles,{"drs_hinge":"DRS_Flap","paint_nodes":["BodyShell"]})
    if protected["technical_candidates"]!=37 or protected["excluded"].get("mechanical",0)!=1 or protected["excluded"].get("drs",0)!=1 or protected["excluded"].get("livery_or_roof",0)!=1:
        fail("inventory protection "+JSON.stringify(protected))
        return
    var before := await measure()
    var a := root.get_texture().get_image()
    if not optimizer.begin(grid,parts):
        fail(optimizer.error)
        return
    for i in parts.size():
        if parts[i].visible or optimizer.batch.multimesh.get_instance_transform(i)!=parts[i].global_transform:
            fail("instance transform or visibility")
            return
    var after := await measure()
    var b := root.get_texture().get_image()
    if a.get_data()!=b.get_data():
        fail("exact RGBA mismatch")
        return
    optimizer.restore()
    var restored := await measure()
    var c := root.get_texture().get_image()
    if a.get_data()!=c.get_data():
        fail("rollback visual mismatch")
        return
    for part in parts:
        if not part.visible or part.mesh!=mesh:
            fail("rollback resource or visibility")
            return
    if before.draw_calls<=0 or after.draw_calls<=0 or after.draw_calls>=before.draw_calls or before.primitives!=after.primitives or restored.draw_calls!=before.draw_calls:
        fail("draw call/primitive/rollback gate "+JSON.stringify([before,after,restored]))
        return
    print("APEX_STATIC_BATCH "+JSON.stringify({"status":"PASS","scope":"synthetic opaque unshaded static boxes","adapter":RenderingServer.get_video_adapter_name(),"instances":40,"before":before,"after":after,"restored":restored,"pixel_identity":"PASS","promotion":"BLOCKED"}))
    quit()
