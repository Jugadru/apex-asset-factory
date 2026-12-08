@tool
extends EditorScenePostImport
## Stage the verified atlas with the draw order of its matching historical LOD.
const Order = preload("res://native_index_order.gd")
var error := ""
var triangles := 0
var changed_surfaces := 0

func restore_surface(target: Dictionary, source: Array, atlas: Array) -> bool:
    var audit := Order.new()
    var plan := audit.align(source, atlas)
    if plan.is_empty() or plan.attribute_mismatch_corners != 0:
        error = "unmatched triangle or changed normal/tangent: " + audit.error
        return false
    var indices: PackedInt32Array = atlas[Mesh.ARRAY_INDEX]
    var ordered: PackedInt32Array = plan.indices
    var data: PackedByteArray = target.index_data.duplicate()
    var width := roundi(float(data.size()) / indices.size())
    if width not in [2, 4] or data.size() != width * indices.size():
        error = "unsupported packed index width"
        return false
    for j in indices.size():
        var offset := j * width
        var decoded := data.decode_u16(offset) if width == 2 else data.decode_u32(offset)
        if decoded != indices[j] or (width == 2 and ordered[j] > 65535):
            error = "packed indices disagree with decoded mesh"
            return false
        if width == 2:
            data.encode_u16(offset, ordered[j])
        else:
            data.encode_u32(offset, ordered[j])
    if data != target.index_data:
        changed_surfaces += 1
    target.index_data = data
    triangles += int(indices.size() / 3.0)
    return true

func restore_mesh(node: MeshInstance3D, reference: MeshInstance3D) -> bool:
    var atlas := node.mesh as ArrayMesh
    if atlas == null or reference == null or reference.mesh == null or reference.mesh.get_surface_count() != atlas.get_surface_count():
        error = "surface coverage"
        return false
    # _surfaces is Godot 4.7.2's packed ArrayMesh serialization. Updating the
    # serialized bytes works in the headless editor without a RenderingDevice.
    var surfaces: Array = atlas.get("_surfaces")
    for i in surfaces.size():
        var mat := node.get_active_material(i)
        var ref_mat := reference.get_active_material(i)
        var arrays := atlas.surface_get_arrays(i)
        if mat == null or ref_mat == null or mat.resource_name != ref_mat.resource_name or not arrays[Mesh.ARRAY_TEX_UV2] is PackedVector2Array:
            error = "missing atlas channel or changed material"
            return false
        if not restore_surface(surfaces[i], reference.mesh.surface_get_arrays(i), arrays):
            return false
    atlas.clear_surfaces()
    atlas.set("_surfaces", surfaces)
    if atlas.get("_surfaces") != surfaces:
        error = "packed surface readback mismatch"
        return false
    return true

func _post_import(scene: Node) -> Object:
    error = ""
    triangles = 0
    changed_surfaces = 0
    var source := load("res://reference/asset.glb") as PackedScene
    if source == null:
        push_error("UV2 order reference missing")
        return null
    var reference := source.instantiate()
    var meshes := scene.find_children("*", "MeshInstance3D", true, false)
    var seen := {}
    if meshes.is_empty() or meshes.size() != reference.find_children("*", "MeshInstance3D", true, false).size():
        error = "mesh coverage"
    for node: MeshInstance3D in meshes:
        if not error.is_empty():
            break
        if node.mesh == null or seen.has(node.mesh):
            error = "missing or shared candidate mesh"
            break
        seen[node.mesh] = true
        if not restore_mesh(node, reference.get_node_or_null(scene.get_path_to(node)) as MeshInstance3D):
            break
    reference.free()
    if not error.is_empty():
        push_error("UV2 order import: " + error)
        return null
    print("APEX_UV2_ORDER ", JSON.stringify({"triangles": triangles, "changed_surfaces": changed_surfaces}))
    return scene
