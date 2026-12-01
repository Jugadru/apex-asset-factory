extends RefCounted
## Explicit caller-owned LOD transaction: release BEFORE changing visibility,
## then bind only the new active, certified leaves, in the same frame.
## Singleton or incompatible groups remain individually rendered.
const Batch = preload("res://dynamic_grid_batch.gd")
var batches: Array[RefCounted]=[]
var error: String=""
var bound_ids: Dictionary={}
var batched_ids: Dictionary={}

func release() -> void:
    for item in batches:
        item.restore()
    batches.clear()
    bound_ids.clear()
    batched_ids.clear()

func bind(anchor: Node3D, active_parts: Array[MeshInstance3D]) -> bool:
    if not batches.is_empty():
        error="release before rebinding"
        return false
    if not is_instance_valid(anchor) or not anchor.is_inside_tree() or anchor.global_transform!=Transform3D.IDENTITY or not anchor.is_visible_in_tree():
        error="invalid batch anchor"
        return false
    bound_ids.clear()
    batched_ids.clear()
    var seen := {}
    var groups := {}
    var probe := Batch.new()
    for part in active_parts:
        if not is_instance_valid(part) or not part.is_inside_tree() or not part.is_visible_in_tree() or seen.has(part.get_instance_id()):
            error="invalid or duplicate active source"
            return false
        seen[part.get_instance_id()]=true
        if part.mesh==null or part.get_child_count()!=0 or part.get_parent_node_3d()==null:
            continue
        if not probe.resource_rejection(part.mesh as ArrayMesh,true).is_empty() or not probe.eligible(part,part.mesh,true):
            continue
        var key := "%d:%d:%d" % [part.mesh.get_instance_id(),part.layers,int(part.cast_shadow)]
        if not groups.has(key):
            groups[key]=[]
        groups[key].append(part)
    for key in groups:
        var parts: Array[MeshInstance3D]=[]
        parts.assign(groups[key])
        if parts.size()<2:
            continue
        var batch := Batch.new()
        if not batch.begin_dynamic(anchor,parts,true,true):
            release()
            error=batch.error
            return false
        batches.append(batch)
        for part in parts:
            batched_ids[part.get_instance_id()]=true
    bound_ids=seen.duplicate()
    return true

func sync() -> bool:
    for item in batches:
        if not item.sync_transforms():
            error=item.error
            release()
            return false
    return true

## Stable membership fast path. No regrouping or LOD visibility changes.
## Caller must release BEFORE switching active LODs. Changed membership
## triggers rollback, not silent rebinding.
func sync_stable(active_parts: Array[MeshInstance3D]) -> bool:
    if bound_ids.is_empty() or active_parts.size()!=bound_ids.size():
        release()
        error="active membership changed"
        return false
    var seen := {}
    for part in active_parts:
        if not is_instance_valid(part) or not part.is_inside_tree():
            release()
            error="invalid active source"
            return false
        var id := part.get_instance_id()
        if not bound_ids.has(id) or seen.has(id):
            release()
            error="active membership changed or duplicate"
            return false
        seen[id]=true
        if not batched_ids.has(id) and not part.is_visible_in_tree():
            release()
            error="individual source no longer visible"
            return false
    return sync()
