extends RefCounted
## Opt-in static grid snapshot only. The caller certifies the parts are immutable.
## No automatic discovery, no mesh re-encoding, no change to the authored assets.
var batch: MultiMeshInstance3D
var originals: Array[MeshInstance3D] = []
var error: String = ""

func reject(reason: String) -> bool:
    error = reason
    return false

func eligible(part: MeshInstance3D, mesh: Mesh, allow_shadows: bool = false, managed_hidden: bool = false) -> bool:
    if not is_instance_valid(part) or not part.is_inside_tree():
        return false
    if managed_hidden:
        # Dynamic owner hides only the source leaf, never its ancestors.
        var ancestor := part.get_parent_node_3d()
        if part.visible or ancestor==null or not ancestor.is_visible_in_tree():
            return false
    elif not part.is_visible_in_tree():
        return false
    if part.mesh != mesh or part.skin != null or part.material_override != null or part.material_overlay != null:
        return false
    for surface in range(mesh.get_surface_count()):
        if part.get_surface_override_material(surface) != null:
            return false
    if part.cast_shadow != GeometryInstance3D.SHADOW_CASTING_SETTING_OFF and not (allow_shadows and part.cast_shadow == GeometryInstance3D.SHADOW_CASTING_SETTING_ON):
        return false
    if part.gi_mode != GeometryInstance3D.GI_MODE_DISABLED or part.transparency != 0.0:
        return false
    if part.visibility_range_begin != 0.0 or part.visibility_range_end != 0.0 or part.extra_cull_margin != 0.0:
        return false
    if part.custom_aabb != AABB() or part.lod_bias != 1.0 or part.ignore_occlusion_culling:
        return false
    # Restrict this first prototype to rigid, orientation-preserving transforms.
    var t := part.global_transform
    if not t.is_finite() or not t.basis.is_conformal() or not is_equal_approx(t.basis.determinant(),1.0):
        return false
    return true

func resource_rejection(mesh: ArrayMesh, allow_multi_surface: bool = false) -> String:
    # Preserve the original single-surface gate unless explicitly enabled.
    if mesh==null or mesh.get_blend_shape_count()!=0 or mesh.get_surface_count()==0:
        return "only one-surface rigid ArrayMesh resources"
    if mesh.get_surface_count()!=1 and not allow_multi_surface:
        return "only one-surface rigid ArrayMesh resources"
    for s in range(mesh.get_surface_count()):
        if mesh.surface_get_primitive_type(s)!=Mesh.PRIMITIVE_TRIANGLES:
            return "only triangle surfaces"
        var arrays := mesh.surface_get_arrays(s)
        if arrays[Mesh.ARRAY_BONES]!=null or arrays[Mesh.ARRAY_WEIGHTS]!=null:
            return "skinned vertex data"
        var raw := RenderingServer.mesh_get_surface(mesh.get_rid(),s)
        if not raw.get("lods",[]).is_empty():
            return "automatic LOD mesh"
        var mat := mesh.surface_get_material(s) as StandardMaterial3D
        if mat==null or mat.transparency!=BaseMaterial3D.TRANSPARENCY_DISABLED or mat.next_pass!=null:
            return "only opaque standard material"
    return ""

func begin(parent: Node3D, parts: Array[MeshInstance3D], allow_shadows: bool = false, allow_multi_surface: bool = false) -> bool:
    if is_instance_valid(batch) or not originals.is_empty():
        return reject("already active")
    if not is_instance_valid(parent) or not parent.is_inside_tree() or not parent.is_visible_in_tree() or parts.size()<2 or parts.size()>4096:
        return reject("invalid parent or count")
    if not parent.global_transform.is_equal_approx(Transform3D.IDENTITY):
        return reject("batch root must be world identity")
    if not is_instance_valid(parts[0]):
        return reject("invalid first part")
    var mesh := parts[0].mesh as ArrayMesh
    var reason := resource_rejection(mesh,allow_multi_surface)
    if not reason.is_empty():
        return reject(reason)
    var seen := {}
    for part in parts:
        if not eligible(part,mesh,allow_shadows) or part.layers!=parts[0].layers or part.cast_shadow!=parts[0].cast_shadow or seen.has(part.get_instance_id()):
            return reject("incompatible or duplicate part")
        seen[part.get_instance_id()]=true
    # All validation precedes any mutation of the original nodes.
    var mm := MultiMesh.new()
    mm.transform_format=MultiMesh.TRANSFORM_3D
    mm.mesh=mesh
    mm.instance_count=parts.size()
    var bounds := AABB()
    for i in parts.size():
        var t := parts[i].global_transform
        mm.set_instance_transform(i,t)
        var b := t * mesh.get_aabb()
        bounds=b if i==0 else bounds.merge(b)
    mm.custom_aabb=bounds
    var instance := MultiMeshInstance3D.new()
    instance.multimesh=mm
    instance.layers=parts[0].layers
    instance.cast_shadow=parts[0].cast_shadow
    instance.gi_mode=GeometryInstance3D.GI_MODE_DISABLED
    parent.add_child(instance)
    batch=instance
    originals.assign(parts)
    for part in originals:
        part.hide()
    return true

func restore() -> void:
    if is_instance_valid(batch):
        batch.hide()
        batch.queue_free()
    batch=null
    for part in originals:
        if is_instance_valid(part):
            part.show()
    originals.clear()
