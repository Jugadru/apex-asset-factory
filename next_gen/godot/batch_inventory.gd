extends RefCounted
## Read-only inventory. Technical compatibility does not certify a part as static.
const Batch = preload("res://static_grid_batch.gd")
const MOVING_PREFIXES = ["Wheel_", "Rim_", "Hub_", "Spokes_", "CenterNut_", "BrakeDisc_", "Caliper_", "Suspension_", "Upright_"]

func protected_reason(part: MeshInstance3D, vehicle: Node3D, contract: Dictionary) -> String:
    var node: Node = part
    while node != null and node != vehicle:
        var name_text := str(node.name)
        for prefix in MOVING_PREFIXES:
            if name_text.begins_with(prefix):
                return "mechanical"
        if name_text == contract.get("drs_hinge",""):
            return "drs"
        if name_text in contract.get("paint_nodes",[]) or name_text=="BodyShell" or name_text=="Canopy" or name_text.begins_with("Mirror_"):
            return "livery_or_roof"
        node=node.get_parent()
    return ""

func scan(vehicles: Array[Node3D], contract: Dictionary, allow_shadows: bool=false, allow_multi_surface: bool=false) -> Dictionary:
    var batch := Batch.new()
    var counts := {}
    var groups := {}
    var group_surfaces := {}
    var part_count := 0
    var surface_count := 0
    var potential := 0
    var paths := {}
    for vehicle in vehicles:
        for item in vehicle.find_children("*","MeshInstance3D",true,false):
            var part := item as MeshInstance3D
            part_count+=1
            if part.mesh!=null:
                surface_count+=part.mesh.get_surface_count()
            var reason := protected_reason(part,vehicle,contract)
            if reason.is_empty():
                reason=batch.resource_rejection(part.mesh as ArrayMesh,allow_multi_surface)
            if reason.is_empty() and (part.get_child_count()!=0 or part.get_parent_node_3d()==null):
                reason="not_dynamic_leaf"
            if reason.is_empty() and not batch.eligible(part,part.mesh,allow_shadows):
                # Explain common blockers without changing the node.
                if part.cast_shadow!=GeometryInstance3D.SHADOW_CASTING_SETTING_OFF and not (allow_shadows and part.cast_shadow==GeometryInstance3D.SHADOW_CASTING_SETTING_ON):
                    reason="shadow_enabled"
                elif part.gi_mode!=GeometryInstance3D.GI_MODE_DISABLED:
                    reason="gi_enabled"
                elif not part.is_visible_in_tree():
                    reason="hidden"
                elif part.material_override!=null or part.material_overlay!=null:
                    reason="material_override"
                else:
                    reason="other_instance_incompatibility"
                    for s in range(part.mesh.get_surface_count()):
                        if part.get_surface_override_material(s)!=null:
                            reason="material_override"
                            break
            if not reason.is_empty():
                counts[reason]=counts.get(reason,0)+1
                continue
            potential+=1
            var key := "%d:%d:%d" % [part.mesh.get_instance_id(),part.layers,int(part.cast_shadow)]
            groups[key]=groups.get(key,0)+1
            group_surfaces[key]=part.mesh.get_surface_count()
            var path := str(vehicle.get_path_to(part))
            paths[path]=paths.get(path,0)+1
    var shared_sizes: Array[int]=[]
    var potential_savings := 0
    for key in groups:
        var n: int=groups[key]
        if n>=2:
            shared_sizes.append(n)
            potential_savings+=(n-1)*int(group_surfaces[key])
    shared_sizes.sort()
    return {"vehicles":vehicles.size(),"parts":part_count,"surfaces":surface_count,
            "excluded":counts,"technical_candidates":potential,"candidate_paths":paths,
            "shared_group_sizes":shared_sizes,"theoretical_single_pass_submission_savings":potential_savings,
            "allow_shadows":allow_shadows,"allow_multi_surface":allow_multi_surface,"static_certification":"NOT_RUN","promotion":"BLOCKED"}
