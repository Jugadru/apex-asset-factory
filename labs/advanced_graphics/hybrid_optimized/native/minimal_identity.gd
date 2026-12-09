extends RefCounted
static func identity_mesh(src:ArrayMesh,id:int)->ArrayMesh:
    var dst:=ArrayMesh.new()
    for i in range(src.get_surface_count()):
        var ar:Array=src.surface_get_arrays(i)
        var aux:PackedFloat32Array=ar[Mesh.ARRAY_CUSTOM0]
        for j in range(aux.size()/4):aux[4*j+2]=float(id)
        ar[Mesh.ARRAY_CUSTOM0]=aux
        for slot in [Mesh.ARRAY_NORMAL,Mesh.ARRAY_TANGENT,Mesh.ARRAY_TEX_UV,Mesh.ARRAY_TEX_UV2,Mesh.ARRAY_CUSTOM1]:ar[slot]=null
        dst.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES,ar,[],{},(Mesh.ARRAY_CUSTOM_RGBA_FLOAT << Mesh.ARRAY_FORMAT_CUSTOM0_SHIFT))
        var actual:Array=dst.surface_get_arrays(i)
        if actual[Mesh.ARRAY_CUSTOM0]!=aux or actual[Mesh.ARRAY_VERTEX]!=ar[Mesh.ARRAY_VERTEX] or actual[Mesh.ARRAY_INDEX]!=ar[Mesh.ARRAY_INDEX]:return null
    return dst
static func payload(mesh:ArrayMesh)->int:
    var total:=0
    for i in range(mesh.get_surface_count()):
        var ar:Array=mesh.surface_get_arrays(i)
        for v in ar:
            if v is PackedVector3Array:total+=v.size()*12
            elif v is PackedVector2Array:total+=v.size()*8
            elif v is PackedFloat32Array or v is PackedInt32Array:total+=v.size()*4
            elif v is PackedByteArray:total+=v.size()
            elif v is PackedColorArray:total+=v.size()*16
    return total
