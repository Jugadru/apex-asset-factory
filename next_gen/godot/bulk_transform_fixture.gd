extends SceneTree
const Batch = preload("res://dynamic_grid_batch.gd")

func _initialize() -> void:
    call_deferred("run")

func fail(reason: String) -> void:
    printerr("APEX_BULK_TRANSFORMS_FAIL ",reason)
    quit(1)

func sample() -> Dictionary:
    var calls: Array[int]=[]
    var prims: Array[int]=[]
    for i in range(24):
        await RenderingServer.frame_post_draw
        if i>=12:
            calls.append(int(Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME)))
            prims.append(int(Performance.get_monitor(Performance.RENDER_TOTAL_PRIMITIVES_IN_FRAME)))
    calls.sort()
    prims.sort()
    return {"draw_calls":calls[6],"primitives":prims[6]}

func shot() -> PackedByteArray:
    return root.get_texture().get_image().get_data()

func pose(parts: Array[MeshInstance3D], step: int) -> void:
    for i in range(parts.size()):
        var part := parts[i]
        var phase := float(step)*.32+float(i)*.19
        part.position=Vector3((i%8-3.5)*2.0+sin(phase)*.16,.5,(floori(i/8.0)-2)*2.0+float(step)*.34)
        part.rotation=Vector3(sin(phase)*.035,sin(phase)*.22,cos(phase)*.025)

func run() -> void:
    var grid := Node3D.new()
    root.add_child(grid)
    var material := StandardMaterial3D.new()
    material.albedo_color=Color(.29,.52,.72)
    material.roughness=.45
    material.metallic=.25
    var secondary := StandardMaterial3D.new()
    secondary.albedo_color=Color(.74,.25,.12)
    secondary.roughness=.82
    secondary.metallic=.0
    var primitive := BoxMesh.new()
    primitive.size=Vector3(.65,1.0,.9)
    var mesh := ArrayMesh.new()
    # Two non-intersecting authored surfaces, sharing one mesh but not material.
    for s in range(2):
        var arrays := primitive.get_mesh_arrays()
        var vertices: PackedVector3Array=arrays[Mesh.ARRAY_VERTEX]
        for i in range(vertices.size()):
            vertices[i].x += -.36 if s==0 else .36
        arrays[Mesh.ARRAY_VERTEX]=vertices
        mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES,arrays)
        mesh.surface_set_material(s,material if s==0 else secondary)
    var parts: Array[MeshInstance3D]=[]
    for i in range(40):
        var part := MeshInstance3D.new()
        part.mesh=mesh
        part.cast_shadow=GeometryInstance3D.SHADOW_CASTING_SETTING_ON
        part.gi_mode=GeometryInstance3D.GI_MODE_DISABLED
        grid.add_child(part)
        part.position=Vector3((i%8-3.5)*2.0,.5,(floori(i/8.0)-2)*2.0)
        parts.append(part)
    var floor := MeshInstance3D.new()
    var plane := PlaneMesh.new()
    plane.size=Vector2(40,40)
    var ground := StandardMaterial3D.new()
    ground.albedo_color=Color(.55,.53,.49)
    ground.roughness=.9
    plane.material=ground
    floor.mesh=plane
    floor.cast_shadow=GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
    root.add_child(floor)
    var env := WorldEnvironment.new()
    env.environment=Environment.new()
    env.environment.background_mode=Environment.BG_COLOR
    env.environment.background_color=Color(.16,.18,.22)
    env.environment.ambient_light_source=Environment.AMBIENT_SOURCE_COLOR
    env.environment.ambient_light_color=Color(.6,.65,.75)
    env.environment.ambient_light_energy=.3
    root.add_child(env)
    var sun := DirectionalLight3D.new()
    sun.rotation_degrees=Vector3(-55,-35,0)
    sun.light_energy=1.1
    sun.shadow_enabled=true
    sun.directional_shadow_mode=DirectionalLight3D.SHADOW_ORTHOGONAL
    sun.directional_shadow_max_distance=100.0
    root.add_child(sun)
    var camera := Camera3D.new()
    root.add_child(camera)
    camera.position=Vector3(12,18,22)
    camera.look_at(Vector3.ZERO)
    camera.projection=Camera3D.PROJECTION_ORTHOGONAL
    camera.size=20
    camera.current=true
    var optimizer := Batch.new()
    var references: Array[PackedByteArray]=[]
    var counters: Array[Dictionary]=[]
    var rows: Array[Dictionary]=[]
    var previous := PackedByteArray()
    for step in range(6):
        pose(parts,step)
        var baseline: Dictionary=await sample()
        var a := shot()
        var aa: Dictionary=await sample()
        if a.is_empty() or a!=shot() or baseline!=aa or (step>0 and previous==a):
            fail("baseline A/A unstable or pose unchanged "+str(step))
            return
        references.append(a)
        counters.append(baseline)
        previous=a
    pose(parts,0)
    if not optimizer.begin_dynamic(grid,parts,true,true):
        fail(optimizer.error)
        return
    var all_passed: bool=true
    for step in range(6):
        pose(parts,step)
        if not optimizer.sync_transforms():
            fail(optimizer.error)
            return
        var mm := optimizer.batch.multimesh
        var reference_buffer: PackedFloat32Array=mm.buffer
        if reference_buffer.size()!=parts.size()*12:
            fail("reference buffer layout")
            return
        # Overwrite with another pose first: cannot pass by leaving old buffer intact.
        pose(parts,(step+1)%6)
        if not optimizer.sync_transforms():
            fail("buffer negative control")
            return
        if mm.buffer==reference_buffer:
            fail("buffer negative control unchanged")
            return
        pose(parts,step)
        if not optimizer.sync_transforms(true):
            fail(optimizer.error)
            return
        if mm.buffer.to_byte_array()!=reference_buffer.to_byte_array():
            fail("bulk versus individual float32 bytes differ")
            return
        var expected_bounds := AABB()
        for i in range(parts.size()):
            var part := parts[i]
            if part.visible or not mm.get_instance_transform(i).is_equal_approx(part.global_transform):
                fail("source transform or visibility mismatch")
                return
            var box := part.global_transform * mesh.get_aabb()
            expected_bounds=box if i==0 else expected_bounds.merge(box)
        if not mm.custom_aabb.is_equal_approx(expected_bounds):
            fail("dynamic bounds mismatch")
            return
        var candidate: Dictionary=await sample()
        var b := shot()
        var bb: Dictionary=await sample()
        if b!=shot() or candidate!=bb:
            fail("candidate A/A unstable "+str(step))
            return
        var a := references[step]
        if a.size()!=b.size() or a.size()%4!=0:
            fail("capture dimensions")
            return
        var different: int=0
        for i in range(0,a.size(),4):
            if a[i]!=b[i] or a[i+1]!=b[i+1] or a[i+2]!=b[i+2] or a[i+3]!=b[i+3]:
                different+=1
        var baseline: Dictionary=counters[step]
        var passed: bool=different==0 and int(candidate["draw_calls"])>0 and int(candidate["draw_calls"])<int(baseline["draw_calls"]) and int(candidate["primitives"])==int(baseline["primitives"])
        rows.append({"pose":step,"before":baseline,"after":candidate,"different_pixels":different,"status":"PASS" if passed else "FAIL"})
        all_passed=all_passed and passed
    # Compare both submission paths with identical input poses, alternating order.
    # Timing includes validation and buffer packing; rendering and pose generation excluded.
    var individual_us: Array[int]=[]
    var bulk_us: Array[int]=[]
    for trial in range(16):
        for mode in ([0,1] if trial%2==0 else [1,0]):
            pose(parts,(trial+2)%6)
            if not optimizer.sync_transforms():
                fail("timing reset")
                return
            pose(parts,trial%6)
            var started := Time.get_ticks_usec()
            if not optimizer.sync_transforms(mode==1):
                fail("timing update")
                return
            var elapsed := Time.get_ticks_usec()-started
            if mode==1:
                bulk_us.append(elapsed)
            else:
                individual_us.append(elapsed)
            await RenderingServer.frame_post_draw
    pose(parts,5)
    if not optimizer.sync_transforms(true):
        fail("post timing sync")
        return
    var final_counts: Dictionary=await sample()
    if shot()!=references[5] or final_counts!=rows[5]["after"]:
        fail("timing changed image or counters")
        return
    individual_us.sort()
    bulk_us.sort()
    var timing := {"samples":16,"individual_us":individual_us,"bulk_us":bulk_us,
        "individual_median_us":(individual_us[7]+individual_us[8])/2.0,
        "bulk_median_us":(bulk_us[7]+bulk_us[8])/2.0,"scope":"CPU submission, synthetic 40-instance group"}
    # An invalid scale must roll back all sources before any partial buffer update.
    parts[0].scale=Vector3(1.2,1.0,1.0)
    if optimizer.sync_transforms(true) or is_instance_valid(optimizer.batch):
        fail("incompatible dynamic source did not abort")
        return
    parts[0].scale=Vector3.ONE
    for part in parts:
        if not part.visible or part.mesh!=mesh:
            fail("fallback did not restore originals")
            return
    var restored: Dictionary=await sample()
    if shot()!=references[5] or restored!=counters[5]:
        fail("rollback image or counters")
        return
    print("APEX_BULK_TRANSFORMS "+JSON.stringify({"status":"PASS" if all_passed else "FAIL","scope":"six deterministic moving poses, 40 synthetic PBR instances, bulk float32 upload","buffer_bytes":"PASS","cpu_timing":timing,"adapter":RenderingServer.get_video_adapter_name(),"poses":rows,"fallback":"PASS","promotion":"BLOCKED"}))
    quit(0 if all_passed else 1)
