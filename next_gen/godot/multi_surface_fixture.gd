extends SceneTree
const Batch = preload("res://static_grid_batch.gd")
const Inventory = preload("res://batch_inventory.gd")

func _initialize() -> void:
    call_deferred("run")

func fail(reason: String) -> void:
    printerr("APEX_MULTI_SURFACE_BATCH_FAIL ",reason)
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
    # Default and shadow-only opt-in must both reject multi-surface meshes.
    if optimizer.begin(grid,parts) or optimizer.begin(grid,parts,true):
        fail("multi-surface mesh accepted without explicit opt-in")
        return
    parts[0].set_surface_override_material(1,material)
    if optimizer.begin(grid,parts,true,true):
        fail("non-first surface override accepted")
        return
    parts[0].set_surface_override_material(1,null)
    secondary.transparency=BaseMaterial3D.TRANSPARENCY_ALPHA
    if optimizer.begin(grid,parts,true,true):
        fail("transparent second surface accepted")
        return
    secondary.transparency=BaseMaterial3D.TRANSPARENCY_DISABLED
    parts[0].cast_shadow=GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
    if optimizer.begin(grid,parts,true,true):
        fail("mixed shadow modes accepted")
        return
    parts[0].cast_shadow=GeometryInstance3D.SHADOW_CASTING_SETTING_ON
    for part in parts:
        if not part.visible or part.mesh!=mesh:
            fail("negative control changed originals")
            return
    var vehicles: Array[Node3D]=[grid]
    var strict := Inventory.new().scan(vehicles,{})
    var expanded := Inventory.new().scan(vehicles,{},true,true)
    if strict["technical_candidates"]!=0 or expanded["technical_candidates"]!=40 or expanded["theoretical_single_pass_submission_savings"]!=78:
        fail("expanded inventory accounting")
        return
    parts[0].cast_shadow=GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
    parts[1].set_surface_override_material(1,material)
    parts[2].name="BodyShell"
    var guarded := Inventory.new().scan(vehicles,{},true,true)
    if guarded["technical_candidates"]!=38 or guarded["shared_group_sizes"]!=[37] or guarded["theoretical_single_pass_submission_savings"]!=72 or guarded["excluded"].get("material_override",0)!=1 or guarded["excluded"].get("livery_or_roof",0)!=1:
        fail("expanded inventory exclusions "+JSON.stringify(guarded))
        return
    parts[0].cast_shadow=GeometryInstance3D.SHADOW_CASTING_SETTING_ON
    parts[1].set_surface_override_material(1,null)
    var baseline := await sample()
    var a := shot()
    var aa := await sample()
    if a.is_empty() or a!=shot() or baseline!=aa:
        fail("baseline A/A unstable")
        return
    # Negative visual control: prove shadows actually contribute to the image.
    sun.shadow_enabled=false
    await sample()
    var without_shadow := shot()
    if a==without_shadow:
        fail("shadows not visible in control")
        return
    sun.shadow_enabled=true
    await sample()
    if a!=shot():
        fail("shadow control did not restore baseline")
        return
    # Verify both distinct surface materials contribute to the actual capture.
    var second_color := secondary.albedo_color
    secondary.albedo_color=Color(.05,.8,.05)
    await sample()
    if a==shot():
        fail("second surface material has no visible contribution")
        return
    secondary.albedo_color=second_color
    await sample()
    if a!=shot():
        fail("second material control did not restore baseline")
        return
    if not optimizer.begin(grid,parts,true,true):
        fail(optimizer.error)
        return
    if optimizer.batch.multimesh.mesh!=mesh or mesh.get_surface_count()!=2 or mesh.surface_get_material(0)!=material or mesh.surface_get_material(1)!=secondary:
        fail("authored mesh or material identity changed")
        return
    if optimizer.batch.cast_shadow!=GeometryInstance3D.SHADOW_CASTING_SETTING_ON:
        fail("batch lost cast-shadow policy")
        return
    var candidate := await sample()
    var b := shot()
    var bb := await sample()
    if b!=shot() or candidate!=bb:
        fail("candidate A/A unstable")
        return
    var different := 0
    if a.size()!=b.size() or a.size()%4!=0:
        fail("capture dimensions")
        return
    for i in range(0,a.size(),4):
        if a[i]!=b[i] or a[i+1]!=b[i+1] or a[i+2]!=b[i+2] or a[i+3]!=b[i+3]:
            different+=1
    optimizer.restore()
    var restored := await sample()
    if a!=shot() or baseline!=restored:
        fail("rollback changed baseline")
        return
    for part in parts:
        if not part.visible or part.mesh!=mesh or part.get_surface_override_material(1)!=null:
            fail("rollback changed original resource")
            return
    var baseline_calls: int = int(baseline["draw_calls"])
    var candidate_calls: int = int(candidate["draw_calls"])
    var baseline_primitives: int = int(baseline["primitives"])
    var candidate_primitives: int = int(candidate["primitives"])
    var passed: bool = different == 0 and candidate_calls > 0 and candidate_calls < baseline_calls and baseline_primitives == candidate_primitives
    print("APEX_MULTI_SURFACE_BATCH "+JSON.stringify({"status":"PASS" if passed else "FAIL","scope":"synthetic lit PBR grid, two distinct opaque surfaces per instance, shadows verified visible","surfaces_per_mesh":2,"second_material_control":"PASS","adapter":RenderingServer.get_video_adapter_name(),"before":baseline,"after":candidate,"restored":restored,"different_pixels":different,"shadow_negative_control":"PASS","promotion":"BLOCKED"}))
    quit(0 if passed else 1)
