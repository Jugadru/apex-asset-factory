extends "res://fixture.gd"

const Order = preload("res://native_index_order.gd")

func _run() -> void:
	var args := OS.get_cmdline_user_args()
	var document := GLTFDocument.new()
	document.texture_map_mode = GLTFDocument.TEXTURE_MAP_MODE_DO_NOT_REMAP
	var state := GLTFState.new()
	state.handle_binary_image = GLTFState.HANDLE_BINARY_IMAGE_MODE_EMBED_AS_UNCOMPRESSED
	var editor := load(args[1]) as PackedScene
	if editor == null or document.append_from_file(args[0],state,8) != OK:
		quit(2)
		return
	var reference := document.generate_scene(state) as Node3D
	var candidate := editor.instantiate() as Node3D
	var order := Order.new()
	var restored := order.apply(candidate,reference,true)
	var saved := false
	if restored:
		var packed := PackedScene.new()
		saved = packed.pack(candidate) == OK and ResourceSaver.save(packed,args[2],ResourceSaver.FLAG_BUNDLE_RESOURCES) == OK
	write_json(args[3],{"status":"PASS" if restored and saved else "FAIL","error":order.error,
		"changed_surfaces":order.changed_surfaces,"matched_triangles":order.matched_triangles,
		"mismatched_attributes":order.mismatched_attributes,"surfaces":order.surfaces})
	reference.free()
	candidate.free()
	quit()
