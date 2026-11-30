extends "res://static_grid_batch.gd"
## Explicit, synchronous visual-only transform updates. Caller owns source
## visibility, resource policy and timing; no physics, no automatic LOD switching.
var anchor: Node3D
var source_mesh: ArrayMesh
var shadow_policy: bool
var surface_policy: bool
var layer_mask: int
var shadow_mode: int

func begin_dynamic(parent: Node3D, parts: Array[MeshInstance3D], allow_shadows: bool = false, allow_multi_surface: bool = false) -> bool:
    if not is_instance_valid(parent) or not parent.is_inside_tree() or parent.global_transform!=Transform3D.IDENTITY:
        return reject("dynamic anchor must be world identity")
    for part in parts:
        if not is_instance_valid(part) or part.get_child_count()!=0 or part.get_parent_node_3d()==null:
            return reject("dynamic source must be a leaf with a Node3D parent")
    if not begin(parent,parts,allow_shadows,allow_multi_surface):
        return false
    anchor=parent
    source_mesh=parts[0].mesh as ArrayMesh
    shadow_policy=allow_shadows
    surface_policy=allow_multi_surface
    layer_mask=parts[0].layers
    shadow_mode=int(parts[0].cast_shadow)
    return true

func abort_sync(reason: String) -> bool:
    restore()
    return reject(reason)

func sync_transforms() -> bool:
    if originals.is_empty():
        return reject("dynamic batch not active")
    if not is_instance_valid(anchor) or not anchor.is_inside_tree() or not anchor.is_visible_in_tree() or anchor.global_transform!=Transform3D.IDENTITY:
        return abort_sync("dynamic anchor changed")
    if not is_instance_valid(batch) or not batch.is_inside_tree() or not batch.is_visible_in_tree() or batch.get_parent()!=anchor or batch.transform!=Transform3D.IDENTITY:
        return abort_sync("batch node changed")
    var mm := batch.multimesh
    if mm==null or mm.mesh!=source_mesh or mm.instance_count!=originals.size() or mm.visible_instance_count not in [-1,originals.size()] or batch.layers!=layer_mask or int(batch.cast_shadow)!=shadow_mode:
        return abort_sync("batch resource changed")
    var reason := resource_rejection(source_mesh,surface_policy)
    if not reason.is_empty():
        return abort_sync(reason)
    # Validate every source and compute the complete update before touching the buffer.
    var transforms: Array[Transform3D]=[]
    var bounds := AABB()
    for part in originals:
        if not eligible(part,source_mesh,shadow_policy,true) or part.get_child_count()!=0 or part.layers!=layer_mask or int(part.cast_shadow)!=shadow_mode:
            return abort_sync("dynamic source incompatible")
        var t := part.global_transform
        var b := t * source_mesh.get_aabb()
        bounds=b if transforms.is_empty() else bounds.merge(b)
        transforms.append(t)
    for i in range(transforms.size()):
        mm.set_instance_transform(i,transforms[i])
    mm.custom_aabb=bounds
    return true
