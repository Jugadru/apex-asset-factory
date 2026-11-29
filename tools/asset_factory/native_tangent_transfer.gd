extends RefCounted
## Diagnostic native tangent transplant. No source asset edits.
var changed_rows: int = 0
var max_delta: float = 0.0
var mapped_corners: int = 0
var error: String = ""

func reject(message: String) -> bool:
    error = message
    return false

func corner_key(arrays: Array, i: int) -> String:
    var p: Vector3 = arrays[Mesh.ARRAY_VERTEX][i]
    var n: Vector3 = arrays[Mesh.ARRAY_NORMAL][i]
    var uv: Vector2 = arrays[Mesh.ARRAY_TEX_UV][i]
    return JSON.stringify([p.x,p.y,p.z,n.x,n.y,n.z,uv.x,uv.y],"",true,true)

func tangent(arrays: Array, i: int) -> Vector4:
    var t: PackedFloat32Array = arrays[Mesh.ARRAY_TANGENT]
    return Vector4(t[4*i],t[4*i+1],t[4*i+2],t[4*i+3])

func triangle_key(keys: Array[String]) -> String:
    var ordered := keys.duplicate()
    ordered.sort()
    return JSON.stringify(ordered)

func transfer(source: Array, target: Array) -> bool:
    var src_ids: PackedInt32Array = source[Mesh.ARRAY_INDEX]
    var dst_ids: PackedInt32Array = target[Mesh.ARRAY_INDEX]
    if src_ids.size() != dst_ids.size() or src_ids.is_empty() or src_ids.size()%3 != 0:
        return reject("corner count drift")
    var records := {}
    for j in range(0,src_ids.size(),3):
        var keys: Array[String] = []
        var tangents := {}
        for k in range(j,j+3):
            var key := corner_key(source,src_ids[k])
            if tangents.has(key):
                return reject("ambiguous reference triangle corner")
            keys.append(key)
            tangents[key] = tangent(source,src_ids[k])
        var tri := triangle_key(keys)
        if records.has(tri):
            if records[tri]["tangents"] != tangents:
                return reject("ambiguous duplicate reference triangle")
            records[tri]["count"] += 1
        else:
            records[tri] = {"tangents":tangents,"count":1}
    var assigned := {}
    for j in range(0,dst_ids.size(),3):
        var keys: Array[String] = []
        for k in range(j,j+3):
            keys.append(corner_key(target,dst_ids[k]))
        var tri := triangle_key(keys)
        if not records.has(tri) or records[tri]["count"] <= 0:
            return reject("unmatched candidate triangle")
        records[tri]["count"] -= 1
        for k in range(3):
            var index := dst_ids[j+k]
            var wanted: Vector4 = records[tri]["tangents"][keys[k]]
            if assigned.has(index) and assigned[index] != wanted:
                return reject("candidate vertex has conflicting source tangents")
            assigned[index] = wanted
            mapped_corners += 1
    if assigned.size() != target[Mesh.ARRAY_VERTEX].size():
        return reject("unmapped candidate vertex")
    for tri in records:
        if records[tri]["count"] != 0:
            return reject("unmatched reference triangle")
    var out: PackedFloat32Array = target[Mesh.ARRAY_TANGENT].duplicate()
    for index in assigned:
        var desired: Vector4 = assigned[index]
        var old := tangent(target,index)
        var n: Vector3 = target[Mesh.ARRAY_NORMAL][index]
        var t := Vector3(desired.x,desired.y,desired.z)
        if not t.is_finite() or absf(t.length()-1.0)>.005 or absf(t.dot(n))>.005 or absf(absf(desired.w)-1.0)>.005:
            return reject("invalid transferred tangent")
        if old != desired:
            changed_rows += 1
        max_delta = maxf(max_delta,maxf(maxf(absf(old.x-desired.x),absf(old.y-desired.y)),maxf(absf(old.z-desired.z),absf(old.w-desired.w))))
        for k in range(4):
            out[4*index+k] = desired[k]
    target[Mesh.ARRAY_TANGENT] = out
    return true

func rebuild(car: Node3D, reference: Node3D, transplant: bool) -> bool:
    var meshes := car.find_children("*","MeshInstance3D",true,false)
    var refs := reference.find_children("*","MeshInstance3D",true,false)
    if meshes.size()!=refs.size():
        return reject("mesh coverage")
    for item in meshes:
        var node := item as MeshInstance3D
        var original := reference.get_node_or_null(car.get_path_to(node)) as MeshInstance3D
        if original == null or original.mesh.get_surface_count()!=node.mesh.get_surface_count():
            return reject("surface coverage "+str(node.name))
        var rebuilt := ArrayMesh.new()
        for s in range(node.mesh.get_surface_count()):
            var arrays := node.mesh.surface_get_arrays(s)
            var ref_arrays := original.mesh.surface_get_arrays(s)
            var material := node.get_active_material(s)
            var ref_mat := original.get_active_material(s)
            if material == null or ref_mat == null or material.resource_name != ref_mat.resource_name:
                return reject("material correspondence")
            if transplant and not transfer(ref_arrays,arrays):
                error = str(node.name)+"/"+str(s)+": "+error
                return false
            rebuilt.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES,arrays)
            rebuilt.surface_set_material(s,material)
            var actual := rebuilt.surface_get_arrays(s)
            for attr in [Mesh.ARRAY_VERTEX,Mesh.ARRAY_NORMAL,Mesh.ARRAY_TEX_UV,Mesh.ARRAY_TEX_UV2,Mesh.ARRAY_INDEX]:
                if actual[attr] != arrays[attr]:
                    return reject("non-tangent array drift")
        node.mesh=rebuilt
    return true
