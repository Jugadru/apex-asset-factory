extends RefCounted
## Diagnostic native tangent transplant. No source asset edits.
var changed_rows: int = 0
var max_delta: float = 0.0
var mapped_corners: int = 0
var error: String = ""
var assigned_source_rows := {}
var verified_surfaces: int = 0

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
    assigned_source_rows.clear()
    var records := {}
    for j in range(0,src_ids.size(),3):
        var keys: Array[String] = []
        var tangents := {}
        var source_rows := {}
        for k in range(j,j+3):
            var key := corner_key(source,src_ids[k])
            if tangents.has(key):
                return reject("ambiguous reference triangle corner")
            keys.append(key)
            tangents[key] = tangent(source,src_ids[k])
            source_rows[key] = src_ids[k]
        var tri := triangle_key(keys)
        if records.has(tri):
            if records[tri]["tangents"] != tangents:
                return reject("ambiguous duplicate reference triangle")
            records[tri]["count"] += 1
        else:
            records[tri] = {"tangents":tangents,"source_rows":source_rows,"count":1}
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
            assigned_source_rows[index] = records[tri]["source_rows"][keys[k]]
            mapped_corners += 1
    if assigned.size() != target[Mesh.ARRAY_VERTEX].size():
        return reject("unmapped candidate vertex")
    for tri in records:
        if records[tri]["count"] != 0:
            return reject("unmatched reference triangle")
    for index in assigned:
        var desired: Vector4 = assigned[index]
        var n: Vector3 = target[Mesh.ARRAY_NORMAL][index]
        var t := Vector3(desired.x,desired.y,desired.z)
        if not t.is_finite() or absf(t.length()-1.0)>.005 or absf(t.dot(n))>.005 or absf(absf(desired.w)-1.0)>.005:
            return reject("invalid transferred tangent")
    return true

# The pinned uncompressed-attribute format stores separate packed 32-bit
# normal and tangent words. Refuse compressed or unexpected layouts.
func tangent_layout(raw: Dictionary) -> Vector2i:
    var format: int = raw["format"]
    var count: int = raw["vertex_count"]
    if count <= 0 or (format & RenderingServer.ARRAY_FLAG_COMPRESS_ATTRIBUTES) != 0:
        return Vector2i(-1,-1)
    if (format & RenderingServer.ARRAY_FORMAT_NORMAL) == 0 or (format & RenderingServer.ARRAY_FORMAT_TANGENT) == 0:
        return Vector2i(-1,-1)
    var offset := RenderingServer.mesh_surface_get_format_offset(format,count,Mesh.ARRAY_TANGENT)
    var normal_offset := RenderingServer.mesh_surface_get_format_offset(format,count,Mesh.ARRAY_NORMAL)
    var stride := RenderingServer.mesh_surface_get_format_normal_tangent_stride(format,count)
    var bytes: PackedByteArray = raw["vertex_data"]
    if stride != 8 or offset != normal_offset+4 or normal_offset < 0 or offset+(count-1)*stride+4 != bytes.size():
        return Vector2i(-1,-1)
    return Vector2i(offset,stride)

func patch_surface(mesh: Mesh, reference: Mesh, s: int, transplant: bool) -> bool:
    var before := RenderingServer.mesh_get_surface(mesh.get_rid(),s)
    var ref_raw := RenderingServer.mesh_get_surface(reference.get_rid(),s)
    var dst_layout := tangent_layout(before)
    var src_layout := tangent_layout(ref_raw)
    if dst_layout.x < 0 or src_layout.x < 0:
        return reject("unsupported native tangent buffer layout")
    var arrays := mesh.surface_get_arrays(s)
    var ref_arrays := reference.surface_get_arrays(s)
    var original: PackedByteArray = before["vertex_data"]
    var patched := original.duplicate()
    var source: PackedByteArray = ref_raw["vertex_data"]
    if transplant:
        if not transfer(ref_arrays,arrays):
            return false
        for index in assigned_source_rows:
            var source_index: int = assigned_source_rows[index]
            var src_offset := src_layout.x+source_index*src_layout.y
            var dst_offset: int = dst_layout.x+index*dst_layout.y
            for k in range(4):
                patched[dst_offset+k] = source[src_offset+k]
    # No ArrayMesh reconstruction or float re-encoding, including in controls.
    RenderingServer.mesh_surface_update_vertex_region(mesh.get_rid(),s,0,patched)
    var after := RenderingServer.mesh_get_surface(mesh.get_rid(),s)
    if after["vertex_data"] != patched:
        return reject("native vertex buffer readback mismatch")
    for key in before:
        if key != "vertex_data" and after.get(key) != before[key]:
            return reject("native surface metadata or buffer drift: "+str(key))
    var actual := mesh.surface_get_arrays(s)
    for attr in range(Mesh.ARRAY_MAX):
        if attr != Mesh.ARRAY_TANGENT and actual[attr] != arrays[attr]:
            return reject("non-tangent array drift: "+str(attr))
    if transplant:
        for index in assigned_source_rows:
            var old := tangent(arrays,index)
            var desired := tangent(ref_arrays,assigned_source_rows[index])
            var got := tangent(actual,index)
            if got != desired:
                return reject("native tangent readback mismatch")
            if old != got:
                changed_rows += 1
            max_delta = maxf(max_delta,maxf(maxf(absf(old.x-got.x),absf(old.y-got.y)),maxf(absf(old.z-got.z),absf(old.w-got.w))))
    elif actual[Mesh.ARRAY_TANGENT] != arrays[Mesh.ARRAY_TANGENT]:
        return reject("control tangent drift")
    verified_surfaces += 1
    return true

func rebuild(car: Node3D, reference: Node3D, transplant: bool) -> bool:
    var meshes := car.find_children("*","MeshInstance3D",true,false)
    var refs := reference.find_children("*","MeshInstance3D",true,false)
    if meshes.size()!=refs.size():
        return reject("mesh coverage")
    var seen := {}
    for item in meshes:
        var node := item as MeshInstance3D
        var original := reference.get_node_or_null(car.get_path_to(node)) as MeshInstance3D
        if original == null or original.mesh.get_surface_count()!=node.mesh.get_surface_count():
            return reject("surface coverage "+str(node.name))
        if seen.has(node.mesh.get_rid()):
            return reject("shared mutable candidate mesh")
        seen[node.mesh.get_rid()] = true
        for s in range(node.mesh.get_surface_count()):
            var material := node.get_active_material(s)
            var ref_mat := original.get_active_material(s)
            if material == null or ref_mat == null or material.resource_name != ref_mat.resource_name:
                return reject("material correspondence")
            if not patch_surface(node.mesh,original.mesh,s,transplant):
                error = str(node.name)+"/"+str(s)+": "+error
                return false
    return true
