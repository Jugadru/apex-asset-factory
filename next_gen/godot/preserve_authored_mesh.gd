@tool
extends EditorScenePostImport

func _post_import(scene: Node) -> Object:
	# The editor optimizes indices before this hook. Decode the authored mesh
	# again and attach it to the already imported node, preserving the hierarchy.
	var document := GLTFDocument.new()
	document.texture_map_mode = GLTFDocument.TEXTURE_MAP_MODE_DO_NOT_REMAP
	var state := GLTFState.new()
	state.handle_binary_image = GLTFState.HANDLE_BINARY_IMAGE_MODE_EMBED_AS_UNCOMPRESSED
	if document.append_from_file(get_source_file(), state, 8) != OK:
		return _fail(scene, null, "GLB source could not be read")
	var original := document.generate_scene(state)
	if original == null:
		return _fail(scene, null, "GLB scene could not be generated")
	var source_meshes := original.find_children("*", "ImporterMeshInstance3D", true, false)
	var imported_meshes := scene.find_children("*", "MeshInstance3D", true, false)
	if source_meshes.size() != imported_meshes.size() or source_meshes.is_empty():
		return _fail(scene, original, "Mesh node counts differ")
	for node in source_meshes:
		var authored := node as ImporterMeshInstance3D
		var path := original.get_path_to(authored)
		var imported := scene.get_node_or_null(path) as MeshInstance3D
		if imported == null or imported.mesh == null or authored.mesh == null:
			return _fail(scene, original, "Missing mesh at %s" % path)
		if imported.mesh.get_surface_count() != authored.mesh.get_surface_count():
			return _fail(scene, original, "Surface counts differ at %s" % path)
		imported.mesh = authored.mesh.get_mesh()
	original.free()
	return scene

func _fail(scene: Node, original: Node, reason: String) -> Object:
	push_error("%s: %s" % [get_source_file(), reason])
	if original != null:
		original.free()
	scene.free()
	return null
