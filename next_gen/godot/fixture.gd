extends SceneTree

const GT = preload("res://gt_vehicle.gd")
var scenes: Array[PackedScene] = []
var cars: Array[Node3D] = []
var problems: Array[String] = []
var camera: Camera3D
var legacy_contract: Dictionary
var asset := "gt"


func _initialize() -> void:
	call_deferred("_run")


func expect(condition: bool, message: String) -> void:
	if not condition and not problems.has(message):
		problems.append(message)


func native_mesh_test(car: Node3D) -> Array:
	var counts := []
	for variant in car.variants:
		for name in legacy_contract.nodes:
			var node := variant.get_node_or_null(NodePath(name)) as Node3D
			expect(node != null, "Missing legacy interface " + name)
			if node == null:
				continue
			var p: Array = legacy_contract.nodes[name].position
			var q: Array = legacy_contract.nodes[name].rotation
			expect(node.position.distance_to(Vector3(p[0],p[1],p[2])) < .00001, "Legacy pivot drift " + name)
			var expected_basis := Basis(Quaternion(q[0],q[1],q[2],q[3]).normalized())
			expect(node.basis.x.distance_to(expected_basis.x) < .00001 and
				node.basis.y.distance_to(expected_basis.y) < .00001 and
				node.basis.z.distance_to(expected_basis.z) < .00001, "Legacy basis drift " + name)
		for halo_name in legacy_contract.get("halo_nodes", []):
			var halo := variant.get_node_or_null(halo_name) as MeshInstance3D
			expect(halo != null and halo.mesh != null, "Active halo module: " + halo_name)
		var data := {"triangles": 0, "vertices": 0, "surfaces": 0, "subpixel_uv2": 0,
			"invalid_tangents": 0, "degenerate_uv0": 0, "automatic_lods": 0, "missing_ao": 0, "min_uv2_altitude_px": INF,
			"min_uv2_area_px2": INF, "packed_mesh_bytes": 0}
		var bounds := AABB()
		var first := true
		for part: MeshInstance3D in variant.find_children("*", "MeshInstance3D", true, false):
			var part_bounds: AABB = part.transform * part.get_aabb()
			bounds = part_bounds if first else bounds.merge(part_bounds)
			first = false
			for surface in part.mesh.get_surface_count():
				var arrays: Array = part.mesh.surface_get_arrays(surface)
				var vertices: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
				var normals: PackedVector3Array = arrays[Mesh.ARRAY_NORMAL]
				var indices: PackedInt32Array = arrays[Mesh.ARRAY_INDEX]
				var uv0: PackedVector2Array = arrays[Mesh.ARRAY_TEX_UV]
				var uv2: PackedVector2Array = arrays[Mesh.ARRAY_TEX_UV2]
				var tangents: PackedFloat32Array = arrays[Mesh.ARRAY_TANGENT]
				data.surfaces += 1
				data.vertices += vertices.size()
				data.triangles += int(indices.size() / 3.0)
				var raw := RenderingServer.mesh_get_surface(part.mesh.get_rid(), surface)
				data.automatic_lods += raw.get("lods", []).size()
				for key in ["vertex_data", "attribute_data", "index_data", "skin_data"]:
					data.packed_mesh_bytes += raw.get(key, PackedByteArray()).size()
				var material := part.mesh.surface_get_material(surface) as StandardMaterial3D
				if material == null or not material.ao_enabled or not material.ao_on_uv2 or material.ao_texture == null:
					data.missing_ao += 1
				if uv0.size() != vertices.size() or uv2.size() != vertices.size() or tangents.size() != 4 * vertices.size():
					problems.append("Missing vertex attributes in " + part.name)
					continue
				for i in vertices.size():
					var b := 4 * i
					var t := Vector3(tangents[b], tangents[b+1], tangents[b+2])
					if not t.is_finite() or absf(t.length()-1.0) > 0.005 or absf(t.dot(normals[i])) > 0.005 or absf(tangents[b+3]) != 1.0:
						data.invalid_tangents += 1
				for i in range(0, indices.size(), 3):
					var a := indices[i]
					var b := indices[i+1]
					var c := indices[i+2]
					var ab := (uv2[b]-uv2[a])*2048.0
					var ac := (uv2[c]-uv2[a])*2048.0
					var edge := maxf(ab.length(), maxf(ac.length(), (ac-ab).length()))
					var twice_area := absf(ab.cross(ac))
					data.min_uv2_altitude_px = minf(data.min_uv2_altitude_px, twice_area/edge if edge > 0.0 else 0.0)
					data.min_uv2_area_px2 = minf(data.min_uv2_area_px2, twice_area/2.0)
					if edge == 0 or twice_area/edge < 1.0 or twice_area < 2.0:
						data.subpixel_uv2 += 1
					if absf((uv0[b]-uv0[a]).cross(uv0[c]-uv0[a])) < 1e-12:
						data.degenerate_uv0 += 1
		for corner in GT.CORNERS:
			var wheel := variant.get_node("Wheel_" + corner) as Node3D
			expect(wheel.basis.y.distance_to(Vector3.RIGHT) < 0.00001, "Wheel axle drift " + corner)
		var envelope: Array = legacy_contract.get("bounds_m", [2, 1.27, 4.65])
		expect(bounds.size.distance_to(Vector3(envelope[0], envelope[1], envelope[2])) < 0.002, "Envelope drift")
		data.bounds_size_m = [bounds.size.x, bounds.size.y, bounds.size.z]
		for key in ["subpixel_uv2", "invalid_tangents", "degenerate_uv0", "automatic_lods", "missing_ao"]:
			expect(data[key] == 0, "Imported mesh fault: " + key)
		if not counts.is_empty():
			expect(data.triangles < counts.back().triangles, "LOD triangles must decrease")
		counts.append(data)
	return counts


func pose_and_lod_test(car: Node3D) -> Array[int]:
	var observed: Array[int] = []
	var steps := [0.,19.,20.,31.,32.,45.,47.,44.,43.,29.,28.,17.,16.,100.,0.]
	var expected := [0,0,1,1,2,2,3,3,2,2,1,1,0,3,0]
	car.apply_wheel_pose("L_F", 0.4, 0.2, 0.025)
	var hinge_name: String = legacy_contract.get("drs_hinge", "")
	if not hinge_name.is_empty():
		car.apply_drs(-.32)
	var livery := load("res://assets/livery-ember.png") as Texture2D
	car.apply_livery(livery, Color("#9b422b"))
	for i in steps.size():
		car.update_lod(steps[i])
		observed.append(car.level)
		var visible := 0
		for variant in car.variants:
			visible += int(variant.visible)
		expect(car.level == expected[i] and visible == 1, "LOD visibility/hysteresis at step %d" % i)
		var active := car.variants[car.level] as Node3D
		var wheel := active.get_node("Wheel_L_F") as Node3D
		var rest: Array = legacy_contract.nodes["Wheel_L_F"].position
		expect(absf(wheel.position.y - float(rest[1]) - .025) < .00001, "Suspension travel across LOD")
		expect(wheel.basis.y.distance_to(Basis(Vector3.UP,.2)*Vector3.RIGHT) < .00001, "Steering across LOD")
		expect(wheel.basis.z.distance_to(Basis(Vector3.UP,.2)*Basis(Vector3.RIGHT,.4)*Vector3.BACK) < .00001,
			"Spin across LOD")
		for paint_name in car.paint_nodes:
			var paint := active.get_node(paint_name) as MeshInstance3D
			expect(paint.get_active_material(0).albedo_texture == livery, "Livery across LOD")
		if not hinge_name.is_empty():
			var hinge := active.get_node(hinge_name) as Node3D
			expect(absf(hinge.rotation.x + .32) < .00001, "DRS pose across LOD")
	return observed


func add_car(position: Vector3) -> Node3D:
	var car := GT.new()
	root.add_child(car)
	car.position = position
	car.configure(scenes, legacy_contract.get("paint_nodes", ["BodyShell"]), legacy_contract.get("drs_hinge", ""))
	return car


func lighting() -> void:
	var env := WorldEnvironment.new()
	env.environment = Environment.new()
	env.environment.background_mode = Environment.BG_COLOR
	env.environment.background_color = Color("#262f3e")
	env.environment.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.environment.ambient_light_color = Color("#c6e0fa")
	env.environment.ambient_light_energy = .62
	root.add_child(env)
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-48,-32,0)
	sun.light_energy = 1.13
	sun.shadow_enabled = true
	root.add_child(sun)
	var floor := MeshInstance3D.new()
	var plane := PlaneMesh.new()
	plane.size = Vector2(180,180)
	var mat := StandardMaterial3D.new()
	mat.albedo_color = Color("#394452")
	plane.material = mat
	floor.mesh = plane
	floor.position.y = -.02
	root.add_child(floor)
	camera = Camera3D.new()
	root.add_child(camera)
	camera.make_current()


func write_json(path: String, data: Dictionary) -> void:
	var file := FileAccess.open(path, FileAccess.WRITE)
	file.store_string(JSON.stringify(data, "  ") + "\n")


func sample(count: int, mode: String, out: String) -> void:
	lighting()
	var rows := ceili(count / 5.0)
	for i in count:
		var x := (i % 5 - 2) * 3.25
		var z := (floori(i / 5.0) - (rows - 1) / 2.0) * 5.25
		var car := add_car(Vector3(x,0,z))
		cars.append(car)
	camera.projection = Camera3D.PROJECTION_ORTHOGONAL
	camera.size = 12.0 + rows * 2.75
	camera.position = Vector3(12,13,-24)
	camera.look_at(Vector3.ZERO)
	var levels := [0,0,0,0]
	for car in cars:
		if mode == "explicit":
			car.update_lod(camera.position.distance_to(car.global_position))
		levels[car.level] += 1
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	var times: Array[float] = []
	var draw_calls: Array[int] = []
	var primitives: Array[int] = []
	var object_counts: Array[int] = []
	var last := Time.get_ticks_usec()
	for i in 210:
		await RenderingServer.frame_post_draw
		var now := Time.get_ticks_usec()
		if i >= 60:
			times.append((now-last)/1000.0)
			draw_calls.append(int(Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME)))
			primitives.append(int(Performance.get_monitor(Performance.RENDER_TOTAL_PRIMITIVES_IN_FRAME)))
			object_counts.append(int(Performance.get_monitor(Performance.RENDER_TOTAL_OBJECTS_IN_FRAME)))
		last = now
	var sorted := times.duplicate()
	sorted.sort()
	var trial := OS.get_cmdline_user_args()[3]
	var stem := "%s-%d-%s" % [mode, count, trial]
	var screen := root.get_texture().get_image()
	if trial == "1":
		expect(screen.save_png(out.path_join("captures/%s-%d.png" % [mode, count])) == OK, "Benchmark capture failed")
	write_json(out.path_join("reports/" + stem + ".json"), {
		"godot": Engine.get_version_info(), "adapter": RenderingServer.get_video_adapter_name(),
		"resolution": [screen.get_width(), screen.get_height()], "vsync": DisplayServer.window_get_vsync_mode(),
		"vehicles": count, "mode": mode, "levels": levels, "warmup": 60,
		"frame_ms": times, "p50_ms": (sorted[74]+sorted[75])/2.0, "p95_ms": sorted[142],
		"reported_video_bytes": Performance.get_monitor(Performance.RENDER_VIDEO_MEM_USED),
		"reported_texture_bytes": Performance.get_monitor(Performance.RENDER_TEXTURE_MEM_USED),
		"reported_buffer_bytes": Performance.get_monitor(Performance.RENDER_BUFFER_MEM_USED),
		"draw_calls": draw_calls, "primitives": primitives, "objects": object_counts,
	})
	quit(0 if problems.is_empty() else 1)


func review(out: String) -> void:
	lighting()
	var car := add_car(Vector3.ZERO)
	camera.position = Vector3(5.0,2.75,-6.4)
	camera.fov = 37.0
	camera.look_at(Vector3(0,.57,0))
	for level in 4:
		car.set_level(level)
		for _frame in 8:
			await RenderingServer.frame_post_draw
		var image := root.get_texture().get_image()
		expect(image.save_png(out.path_join("captures/godot-lod%d.png" % level)) == OK, "LOD capture")
	car.set_level(0)
	car.apply_livery(load("res://assets/livery-ember.png") as Texture2D, Color("#9b422b"))
	camera.position = Vector3(-5.2,2.56,6.42)
	camera.look_at(Vector3(0,.57,0))
	for _frame in 8:
		await RenderingServer.frame_post_draw
	expect(root.get_texture().get_image().save_png(out.path_join("captures/godot-ember.png")) == OK,
		"Livery capture")
	for part: MeshInstance3D in car.variants[0].find_children("*", "MeshInstance3D", true, false):
		for surface in part.mesh.get_surface_count():
			var flat := part.get_active_material(surface).duplicate() as StandardMaterial3D
			flat.ao_enabled = false
			part.set_surface_override_material(surface, flat)
	for _frame in 8:
		await RenderingServer.frame_post_draw
	expect(root.get_texture().get_image().save_png(out.path_join("captures/godot-ember-ao-off.png")) == OK,
		"AO comparison capture")
	quit(0 if problems.is_empty() else 1)


func _run() -> void:
	var options := OS.get_cmdline_user_args()
	if options.is_empty():
		push_error("Pass the output directory after --")
		quit(2)
		return
	var out := options[0]
	var contracts: Array[String] = []
	for profile in ["gt", "monoposto-2012", "monoposto-moderno", "endurance"]:
		if FileAccess.file_exists("res://legacy-%s-contract.json" % profile):
			contracts.append(profile)
	if contracts.size() != 1:
		push_error("A fixture must stage exactly one vehicle contract")
		quit(2)
		return
	asset = contracts[0]
	legacy_contract = JSON.parse_string(FileAccess.get_file_as_string("res://legacy-%s-contract.json" % asset))
	var bundled := options.size() == 2 and options[1] == "native-suite"
	var pattern := "res://apex-%s-lod%d-portable.scn" if bundled else "res://assets/apex-%s-lod%d.glb"
	for i in 4:
		var scene := load(pattern % [asset,i]) as PackedScene
		if scene == null:
			push_error("Missing import LOD%d" % i)
			quit(2)
			return
		scenes.append(scene)
	if options.size() > 1 and options[1] == "review":
		await review(out)
		return
	if options.size() == 4:
		await sample(int(options[1]), options[2], out)
		return
	var car := add_car(Vector3.ZERO)
	var geometry := native_mesh_test(car)
	var transitions := pose_and_lod_test(car)
	write_json(out.path_join("reports/godot-bundled.json" if bundled else "reports/godot-native.json"), {
		"godot": Engine.get_version_info(), "asset": asset, "geometry": geometry, "levels": transitions, "problems": problems,
		"legacy_named_pivots_per_lod": legacy_contract.nodes.size(),
		"status": "PASS" if problems.is_empty() else "FAIL",
	})
	for issue in problems:
		push_error(issue)
	quit(0 if problems.is_empty() else 1)
