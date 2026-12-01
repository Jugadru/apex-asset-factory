extends SceneTree
const Groups = preload("res://lod_batch_groups.gd")
const Controller = preload("res://explicit_lod_controller.gd")

func _initialize() -> void:
    call_deferred("run")

func fail(reason: String) -> void:
    printerr("APEX_LOD_BATCH_FAIL ",reason)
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

# Synthetic distances exercise the actual shared hysteresis controller,
# not an assertion about camera distance in a real track.
func set_pose(cars: Array[Node3D], step: int) -> void:
    for i in range(cars.size()):
        var phase := float(step)*.32+float(i)*.19
        cars[i].position=Vector3((i%8-3.5)*2.0+sin(phase)*.16,0,(floori(i/8.0)-2)*2.0+float(step)*.18)
        cars[i].rotation.y=sin(phase)*.22

func active(cars: Array[Node3D], distances: Array, expected: Array) -> Array[MeshInstance3D]:
    var result: Array[MeshInstance3D]=[]
    for i in range(cars.size()):
        var car := cars[i]
        if not car.update_distance(float(distances[i%4])) or car.current_level!=int(expected[i%4]):
            return []
        var count := 0
        for level in range(4):
            if car.levels[level].visible:
                count+=1
        if count!=1:
            return []
        result.append(car.levels[car.current_level].get_node("Part") as MeshInstance3D)
    return result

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
    var meshes: Array[ArrayMesh]=[]
    for level in range(4):
        var primitive := BoxMesh.new()
        primitive.size=Vector3(.65,1.0,.9)
        primitive.subdivide_width=3-level
        primitive.subdivide_height=3-level
        primitive.subdivide_depth=3-level
        var mesh := ArrayMesh.new()
        for s in range(2):
            var arrays := primitive.get_mesh_arrays()
            var vertices: PackedVector3Array=arrays[Mesh.ARRAY_VERTEX]
            for i in range(vertices.size()):
                vertices[i].x += -.36 if s==0 else .36
            arrays[Mesh.ARRAY_VERTEX]=vertices
            mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES,arrays)
            mesh.surface_set_material(s,material if s==0 else secondary)
        meshes.append(mesh)
    var cars: Array[Node3D]=[]
    for i in range(40):
        var car := Controller.new()
        grid.add_child(car)
        car.thresholds.assign([18.0,30.0,45.0])
        car.hysteresis=2.0
        for level in range(4):
            var variant := Node3D.new()
            variant.name="LOD%d" % level
            car.add_child(variant)
            var part := MeshInstance3D.new()
            part.name="Part"
            part.mesh=meshes[level]
            part.cast_shadow=GeometryInstance3D.SHADOW_CASTING_SETTING_ON
            part.gi_mode=GeometryInstance3D.GI_MODE_DISABLED
            variant.add_child(part)
            part.position.y=.5
        if not car.configure():
            fail("controller configure")
            return
        cars.append(car)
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
    var schedule := [[0,0,0,0],[20,32,47,0],[19,31,46,0],[16,28,43,100],[0,0,0,0]]
    var expected := [[0,0,0,0],[1,2,3,0],[1,2,3,0],[0,1,2,3],[0,0,0,0]]
    var refs: Array[PackedByteArray]=[]
    var counters: Array[Dictionary]=[]
    var rows: Array[Dictionary]=[]
    var groups := Groups.new()
    for step in range(schedule.size()):
        set_pose(cars,step)
        var parts := active(cars,schedule[step],expected[step])
        if parts.size()!=40:
            fail("reference LOD schedule")
            return
        var baseline: Dictionary=await sample()
        var a := shot()
        var aa: Dictionary=await sample()
        if a.is_empty() or a!=shot() or baseline!=aa:
            fail("baseline A/A")
            return
        refs.append(a)
        counters.append(baseline)
    var all_passed: bool=true
    for step in range(schedule.size()):
        groups.release()
        set_pose(cars,step)
        var parts := active(cars,schedule[step],expected[step])
        if parts.size()!=40 or not groups.bind(grid,parts) or not groups.sync():
            fail("candidate LOD transaction "+groups.error)
            return
        var expected_groups: int=1 if step==0 or step==4 else 4
        if groups.batches.size()!=expected_groups:
            fail("unexpected batch group count")
            return
        for car in cars:
            for level in range(4):
                var leaf := car.levels[level].get_node("Part") as MeshInstance3D
                if leaf.is_visible_in_tree() or (level!=car.current_level and not leaf.visible):
                    fail("inactive level or source visibility drift")
                    return
        var candidate: Dictionary=await sample()
        var b := shot()
        var bb: Dictionary=await sample()
        if b!=shot() or candidate!=bb:
            fail("candidate A/A")
            return
        var a := refs[step]
        if a.size()!=b.size() or a.size()%4!=0:
            fail("capture dimensions")
            return
        var different: int=0
        for i in range(0,a.size(),4):
            if a[i]!=b[i] or a[i+1]!=b[i+1] or a[i+2]!=b[i+2] or a[i+3]!=b[i+3]:
                different+=1
        var baseline: Dictionary=counters[step]
        var passed: bool=different==0 and int(candidate["draw_calls"])>0 and int(candidate["draw_calls"])<int(baseline["draw_calls"]) and int(candidate["primitives"])==int(baseline["primitives"])
        rows.append({"step":step,"levels":expected[step],"groups":expected_groups,"before":baseline,"after":candidate,"different_pixels":different,"status":"PASS" if passed else "FAIL"})
        all_passed=all_passed and passed
    groups.release()
    var restored: Dictionary=await sample()
    if shot()!=refs[4] or restored!=counters[4]:
        fail("final rollback image or counters")
        return
    # Singleton remains individual; invalid duplicate leaves must not hide anything.
    var final_parts := active(cars,schedule[4],expected[4])
    var singleton: Array[MeshInstance3D]=[final_parts[0]]
    if not groups.bind(grid,singleton) or not groups.batches.is_empty() or not singleton[0].is_visible_in_tree():
        fail("singleton handling")
        return
    var duplicates: Array[MeshInstance3D]=[final_parts[0],final_parts[0]]
    if groups.bind(grid,duplicates) or not final_parts[0].is_visible_in_tree():
        fail("duplicate handling")
        return
    print("APEX_LOD_BATCH "+JSON.stringify({"status":"PASS" if all_passed else "FAIL","scope":"five synthetic mixed LOD states, 40 moving controllers, shared meshes, lit shadows","adapter":RenderingServer.get_video_adapter_name(),"steps":rows,"rollback":"PASS","singleton":"PASS","promotion":"BLOCKED"}))
    quit(0 if all_passed else 1)
