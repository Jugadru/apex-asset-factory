@tool
extends RefCounted
## Diagnostic only: compare oriented corner streams and optionally restore reference order.
var error: String = ""
var surfaces: Array = []
var changed_surfaces: int = 0
var mismatched_attributes: int = 0
var matched_triangles: int = 0

func reject(message: String) -> bool:
    error=message
    return false

func corner(a: Array, i: int) -> String:
    var p: Vector3=a[Mesh.ARRAY_VERTEX][i]
    var u: Vector2=a[Mesh.ARRAY_TEX_UV][i]
    return JSON.stringify([p.x,p.y,p.z,u.x,u.y],"",true,true)

func attributes(a: Array, i: int) -> Array:
    var n: Vector3=a[Mesh.ARRAY_NORMAL][i]
    var t: PackedFloat32Array=a[Mesh.ARRAY_TANGENT]
    return [n.x,n.y,n.z,t[4*i],t[4*i+1],t[4*i+2],t[4*i+3]]

# Cyclic rotations preserve winding; reversed faces are not accepted.
func triangle_key(keys: Array[String]) -> String:
    var rotations: Array[String]=[]
    for j in range(3):
        rotations.append(JSON.stringify([keys[j],keys[(j+1)%3],keys[(j+2)%3]]))
    rotations.sort()
    return rotations[0]

func align(src: Array,dst: Array) -> Dictionary:
    var si: PackedInt32Array=src[Mesh.ARRAY_INDEX]
    var di: PackedInt32Array=dst[Mesh.ARRAY_INDEX]
    if si.is_empty() or si.size()!=di.size() or si.size()%3!=0:
        reject("index count mismatch")
        return {}
    var lookup := {}
    for j in range(0,di.size(),3):
        var keys: Array[String]=[]
        var rows := {}
        for k in range(j,j+3):
            var index := di[k]
            var key := corner(dst,index)
            keys.append(key)
            rows[key]=index
        if rows.size()!=3:
            reject("ambiguous triangle corner")
            return {}
        var signature := triangle_key(keys)
        # Reject duplicate faces instead of guessing which UV2 island to move.
        if lookup.has(signature):
            reject("ambiguous duplicate oriented face")
            return {}
        lookup[signature]={"rows":rows,"ordinal":int(j/3.0)}
    var ordered := PackedInt32Array()
    var moved := 0
    var rotated := 0
    var mismatches := 0
    var max_delta := 0.0
    for j in range(0,si.size(),3):
        var keys: Array[String]=[]
        for k in range(j,j+3):
            keys.append(corner(src,si[k]))
        var signature := triangle_key(keys)
        if not lookup.has(signature):
            reject("oriented face correspondence failure")
            return {}
        var item: Dictionary=lookup[signature]
        lookup.erase(signature)
        if item["ordinal"]!=int(j/3.0):
            moved+=1
        var first: int=item["rows"][keys[0]]
        if first!=di[3*item["ordinal"]]:
            rotated+=1
        for k in range(3):
            var index: int=item["rows"][keys[k]]
            var a := attributes(src,si[j+k])
            var b := attributes(dst,index)
            if a!=b:
                mismatches+=1
                for m in range(a.size()):
                    max_delta=maxf(max_delta,absf(a[m]-b[m]))
            ordered.append(index)
    if not lookup.is_empty() or ordered.size()!=di.size():
        reject("incomplete triangle coverage")
        return {}
    return {"indices":ordered,"moved_triangles":moved,"rotated_triangles":rotated,
            "attribute_mismatch_corners":mismatches,"max_attribute_delta":max_delta}

func apply(car: Node3D,reference: Node3D,restore: bool) -> bool:
    var meshes := car.find_children("*","MeshInstance3D",true,false)
    if meshes.size()!=reference.find_children("*","MeshInstance3D",true,false).size():
        return reject("mesh coverage")
    var seen := {}
    for item in meshes:
        var node := item as MeshInstance3D
        var ref := reference.get_node_or_null(car.get_path_to(node)) as MeshInstance3D
        if ref==null or ref.mesh.get_surface_count()!=node.mesh.get_surface_count():
            return reject("surface correspondence")
        if seen.has(node.mesh.get_rid()):
            return reject("shared mutable mesh")
        seen[node.mesh.get_rid()]=true
        for s in range(node.mesh.get_surface_count()):
            var old := node.mesh.surface_get_arrays(s)
            var source := ref.mesh.surface_get_arrays(s)
            var a := node.get_active_material(s)
            var b := ref.get_active_material(s)
            if a==null or b==null or a.resource_name!=b.resource_name:
                return reject("material correspondence")
            var plan := align(source,old)
            if plan.is_empty():
                error=str(node.name)+"/"+str(s)+": "+error
                return false
            var indices: PackedInt32Array=old[Mesh.ARRAY_INDEX]
            var ordered: PackedInt32Array=plan["indices"]
            matched_triangles+=int(indices.size()/3.0)
            mismatched_attributes+=plan["attribute_mismatch_corners"]
            if plan["moved_triangles"]>0 or plan["rotated_triangles"]>0 or plan["attribute_mismatch_corners"]>0:
                var details:=plan.duplicate()
                details.erase("indices")
                details["mesh"]=str(car.get_path_to(node))
                details["surface"]=s
                surfaces.append(details)
            # Refuse a corrective claim when the packed normal/tangent data differ.
            if restore and plan["attribute_mismatch_corners"]>0:
                return reject("native normal/tangent difference; index-only intervention not isolated")
            var raw := RenderingServer.mesh_get_surface(node.mesh.get_rid(),s)
            var original: PackedByteArray=raw["index_data"]
            var target:=original.duplicate()
            if original.size()!=indices.size()*2 and original.size()!=indices.size()*4:
                return reject("unsupported native index stride")
            var width:=int(original.size()/float(indices.size()))
            # Verify the raw stream agrees with the decoded stream before writing.
            for i in range(indices.size()):
                var got:=original.decode_u16(i*width) if width==2 else original.decode_u32(i*width)
                if got!=indices[i]:
                    return reject("native index encoding mismatch")
                var next:=ordered[i] if restore else indices[i]
                if width==2:
                    if next>65535:
                        return reject("index overflow")
                    target.encode_u16(i*width,next)
                else:
                    target.encode_u32(i*width,next)
            if target!=original:
                changed_surfaces+=1
            RenderingServer.mesh_surface_update_index_region(node.mesh.get_rid(),s,0,target)
            var after:=RenderingServer.mesh_get_surface(node.mesh.get_rid(),s)
            if after["index_data"]!=target:
                return reject("native index readback mismatch")
            for key in raw:
                if key!="index_data" and raw[key]!=after.get(key):
                    return reject("non-index buffer drift "+str(key))
            var readback:=node.mesh.surface_get_arrays(s)
            if readback[Mesh.ARRAY_INDEX]!=(ordered if restore else indices):
                return reject("decoded index drift")
            for attr in range(Mesh.ARRAY_MAX):
                if attr!=Mesh.ARRAY_INDEX and old[attr]!=readback[attr]:
                    return reject("non-index decoded array drift")
    return true
