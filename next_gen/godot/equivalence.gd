extends "res://fixture.gd"

func _run() -> void:
	var args := OS.get_cmdline_user_args()
	var path: String = args[0]
	var mode: String = args[1]
	var output: String = args[2]
	var car: Node3D
	if mode in ["portable", "persist-portable"]:
		var document := GLTFDocument.new()
		document.texture_map_mode = GLTFDocument.TEXTURE_MAP_MODE_DO_NOT_REMAP
		var state := GLTFState.new()
		state.handle_binary_image = GLTFState.HANDLE_BINARY_IMAGE_MODE_EMBED_AS_UNCOMPRESSED
		if document.append_from_file(path, state, 8) != OK:
			quit(2)
			return
		car = document.generate_scene(state) as Node3D
	else:
		var scene := ResourceLoader.load(path) as PackedScene
		if scene == null:
			quit(2)
			return
		if mode == "persist":
			quit(0 if ResourceSaver.save(scene, output, ResourceSaver.FLAG_BUNDLE_RESOURCES) == OK else 2)
			return
		car = scene.instantiate() as Node3D
	if car == null:
		quit(2)
		return
	if mode == "persist-portable":
		var packed := PackedScene.new()
		var ok := packed.pack(car) == OK and ResourceSaver.save(packed, output, ResourceSaver.FLAG_BUNDLE_RESOURCES) == OK
		car.free()
		quit(0 if ok else 2)
		return
	lighting()
	root.add_child(car)
	camera.position = Vector3(5.0,2.75,-6.4)
	camera.fov = 37.0
	camera.look_at(Vector3(0,.57,0))
	for frame in 12:
		await RenderingServer.frame_post_draw
	quit(0 if root.get_texture().get_image().save_png(output) == OK else 2)
