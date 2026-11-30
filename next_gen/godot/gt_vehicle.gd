extends Node3D

const THRESHOLDS := [18.0, 30.0, 45.0]
const HYSTERESIS := 2.0
const Controller = preload("res://explicit_lod_controller.gd")
var controller := Controller.new()
const CORNERS := ["L_F", "R_F", "L_R", "R_R"]
const ROTATING := ["Wheel", "Rim", "Hub", "Spokes", "CenterNut", "BrakeDisc"]
const STATIONARY := ["Caliper", "Suspension", "Upright"]
var level := -1
var variants: Array[Node3D] = []
var mechanical: Array[Dictionary] = []
var paint_nodes: Array
var drs_nodes: Array[Node3D] = []


func configure(scenes: Array[PackedScene], paint_targets: Array, hinge_name: String) -> void:
	assert(scenes.size() == 4 and variants.is_empty())
	paint_nodes = paint_targets
	controller.thresholds.assign(THRESHOLDS)
	controller.hysteresis = HYSTERESIS
	add_child(controller)
	for scene in scenes:
		var variant := scene.instantiate() as Node3D
		variant.name = "LOD%d" % variants.size()
		controller.add_child(variant)
		variants.append(variant)
		if not hinge_name.is_empty():
			drs_nodes.append(variant.get_node(hinge_name) as Node3D)
		var parts := {}
		for corner in CORNERS:
			for prefix in ROTATING + STATIONARY:
				var part_name: String = prefix + "_" + corner
				var part := variant.get_node_or_null(NodePath(part_name)) as Node3D
				if part:
					parts[part_name] = [part, part.transform]
		mechanical.append(parts)
	assert(controller.configure())
	level = controller.current_level


func set_level(next: int) -> void:
	controller._apply(next)
	level = controller.current_level


func update_lod(distance: float) -> void:
	assert(controller.update_distance(distance))
	level = controller.current_level


func apply_wheel_pose(corner: String, spin: float, steering: float, travel: float) -> void:
	assert(CORNERS.has(corner))
	var steer_basis := Basis(Vector3.UP, steering)
	for parts in mechanical:
		for prefix in ROTATING + STATIONARY:
			var key: String = prefix + "_" + corner
			if not parts.has(key):
				continue
			var part := parts[key][0] as Node3D
			var rest: Transform3D = parts[key][1]
			var basis := steer_basis * rest.basis
			if prefix in ROTATING:
				basis *= Basis(Vector3.UP, spin)
			part.transform = Transform3D(basis, rest.origin + Vector3.UP * travel)


func apply_livery(texture: Texture2D, roof_color: Color) -> void:
	for variant in variants:
		for target in paint_nodes:
			var body := variant.get_node(target) as MeshInstance3D
			for surface in body.mesh.get_surface_count():
				var original := body.mesh.surface_get_material(surface) as StandardMaterial3D
				if original.resource_name == "Paint":
					var paint := original.duplicate() as StandardMaterial3D
					paint.albedo_texture = texture
					body.set_surface_override_material(surface, paint)

		for part: MeshInstance3D in variant.find_children("*", "MeshInstance3D", true, false):
			if not (part.name == "Canopy" or part.name.begins_with("Mirror_")):
				continue
			for surface in part.mesh.get_surface_count():
				var original := part.mesh.surface_get_material(surface) as StandardMaterial3D
				if original.resource_name == "Roof":
					var roof := original.duplicate() as StandardMaterial3D
					roof.albedo_color = roof_color
					part.set_surface_override_material(surface, roof)


func apply_drs(angle: float) -> void:
	for hinge in drs_nodes:
		hinge.rotation.x = angle
