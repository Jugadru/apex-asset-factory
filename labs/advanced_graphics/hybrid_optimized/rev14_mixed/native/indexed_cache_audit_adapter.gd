extends RefCounted
# Experimental adapter: preserve existing MeshInstance3D nodes, hierarchy and local transforms.
# Refuse unsupported geometry attributes rather than discard them.
static func snapshot(car:Node3D) -> Dictionary:
    var out:Dictionary={}
    for n in car.find_children("*","Node3D",true,false):
        out[str(car.get_path_to(n))]=n.transform
    return out
static func build(car:Node3D,rows:Array,manifest:Dictionary,textures:Dictionary,shader:Shader) -> Dictionary:
    var original:=snapshot(car)
    var tiles:Dictionary={}
    for t in manifest.uv_remap:
        var s:int=int(t.surface)
        if not tiles.has(s):tiles[s]=[]
        tiles[s].append(t)
    var source_index:=0
    var face_offset:=0
    var chart_id:=0
    var id_map:Array=[]
    var total:=0
    var pending:Array=[]
    for item in car.find_children("*","MeshInstance3D",true,false):
        var part:=item as MeshInstance3D
        var src:=part.mesh as ArrayMesh
        if src==null or src.get_blend_shape_count()!=0 or part.skin!=null or part.material_override!=null:return {"error":"unsupported source mesh"}
        var result:=ArrayMesh.new()
        var indexed:=ArrayMesh.new()
        var overrides:Array=[]
        for s in range(src.get_surface_count()):
            if source_index>=rows.size() or not tiles.has(source_index):return {"error":"missing source surface"}
            var row:Dictionary=rows[source_index]
            var a:Array=src.surface_get_arrays(s)
            var p:PackedVector3Array=a[Mesh.ARRAY_VERTEX]
            var n:PackedVector3Array=a[Mesh.ARRAY_NORMAL]
            var uv:PackedVector2Array=a[Mesh.ARRAY_TEX_UV]
            var uv2:PackedVector2Array=a[Mesh.ARRAY_TEX_UV2]
            var ids:PackedInt32Array=a[Mesh.ARRAY_INDEX]
            if row.component!=str(part.name) or int(row.surface)!=s or src.surface_get_primitive_type(s)!=Mesh.PRIMITIVE_TRIANGLES:return {"error":"source surface identity"}
            if p.size()*3!=row.p.size() or n.size()!=p.size() or uv.size()!=p.size() or uv2.size()!=p.size() or ids.size()!=row.ids.size() or row.frames.size()!=p.size()*4:return {"error":"source extent"}
            for k in range(a.size()):
                if k not in [Mesh.ARRAY_VERTEX,Mesh.ARRAY_NORMAL,Mesh.ARRAY_TANGENT,Mesh.ARRAY_TEX_UV,Mesh.ARRAY_TEX_UV2,Mesh.ARRAY_INDEX] and a[k]!=null:return {"error":"unsupported vertex attribute"}
            for i in range(p.size()):
                if p[i]!=Vector3(row.p[3*i],row.p[3*i+1],row.p[3*i+2]) or n[i]!=Vector3(row.n[3*i],row.n[3*i+1],row.n[3*i+2]) or uv2[i]!=Vector2(row.uv[2*i],row.uv[2*i+1]):return {"error":"source corner drift"}
            for i in range(ids.size()):
                if ids[i]!=int(row.ids[i]):return {"error":"source index drift"}
            var seen:=PackedByteArray()
            seen.resize(ids.size()/3)
            seen.fill(0)
            var batches:Dictionary={}
            for t in tiles[source_index]:
                var key:String="%dx%d-%d"%[int(t.shape[0]),int(t.shape[1]),int(t.layer)]
                if not batches.has(key):batches[key]=[]
                batches[key].append(t)
            # Keep chart IDs in the qualified split traversal order, even when surfaces are regrouped.
            var chart_ids:Dictionary={}
            var regrouped:Dictionary={}
            for key in batches:
                for t in batches[key]:
                    chart_id+=1
                    chart_ids[int(t.faces[0])]=chart_id
                    id_map.append({"chart":chart_id,"surface":source_index,"path":str(car.get_path_to(part)),"component":str(part.name),"face_offset":face_offset,"faces":t.faces})
                    var group:String="%dx%d"%[int(t.shape[0]),int(t.shape[1])]
                    if not regrouped.has(group):regrouped[group]=[]
                    regrouped[group].append(t)
            batches=regrouped
            for key in batches:
                var pp:=PackedVector3Array()
                var nn:=PackedVector3Array()
                var uu:=PackedVector2Array()
                var vv:=PackedVector2Array()
                var tt:=PackedFloat32Array()
                var aux:=PackedFloat32Array()
                var layers:=PackedFloat32Array()
                var shape:Array=batches[key][0].shape
                for t in batches[key]:
                    var stable_id:int=chart_ids[int(t.faces[0])]
                    for j in range(t.faces.size()):
                        var fi:int=int(t.faces[j])
                        if fi<0 or fi>=seen.size() or seen[fi]!=0:return {"error":"face ownership"}
                        seen[fi]=1
                        for c in range(3):
                            var i:int=ids[3*fi+c]
                            pp.append(p[i]);nn.append(n[i]);uu.append(uv[i])
                            vv.append(Vector2(t.uv[j][c][0],t.uv[j][c][1]))
                            aux.append_array([uv2[i].x,uv2[i].y,float(stable_id),float(face_offset+fi+1)])
                            layers.append(float(t.layer))
                            for k in range(4):tt.append(float(row.frames[4*i+k]))
                var arrays:Array=[]
                arrays.resize(Mesh.ARRAY_MAX)
                arrays[Mesh.ARRAY_VERTEX]=pp;arrays[Mesh.ARRAY_NORMAL]=nn;arrays[Mesh.ARRAY_TANGENT]=tt;arrays[Mesh.ARRAY_TEX_UV]=uu;arrays[Mesh.ARRAY_TEX_UV2]=vv
                arrays[Mesh.ARRAY_CUSTOM0]=aux
                arrays[Mesh.ARRAY_CUSTOM1]=layers
                result.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES,arrays,[],{},(Mesh.ARRAY_CUSTOM_RGBA_FLOAT << Mesh.ARRAY_FORMAT_CUSTOM0_SHIFT) | (Mesh.ARRAY_CUSTOM_R_FLOAT << Mesh.ARRAY_FORMAT_CUSTOM1_SHIFT))
                var actual:Array=result.surface_get_arrays(result.get_surface_count()-1)
                if actual[Mesh.ARRAY_CUSTOM1]!=layers:return {"error":"layer drift"}
                if actual[Mesh.ARRAY_CUSTOM0]!=aux:return {"error":"original UV/ID drift"}
                if actual[Mesh.ARRAY_VERTEX]!=pp or actual[Mesh.ARRAY_TEX_UV]!=uu or actual[Mesh.ARRAY_TEX_UV2]!=vv:return {"error":"rebuilt geometry/UV drift"}
                for j in range(nn.size()):
                    if actual[Mesh.ARRAY_NORMAL][j].distance_to(nn[j])>0.002:return {"error":"rebuilt normal drift"}
                var texkey:String="%dx%d"%[int(shape[0]),int(shape[1])]
                if not textures.has(texkey):return {"error":"missing texture group"}
                var mat:=ShaderMaterial.new()
                mat.shader=shader
                for ci in range(3):
                    for mip in range(3):mat.set_shader_parameter(["col","orm","nor"][ci]+str(mip),textures[texkey][ci*3+mip])
                result.surface_set_material(result.get_surface_count()-1,mat)
                # Use exact source corner attributes except per-triangle ID, retained on diagnostic mesh.
                var ix:=PackedInt32Array();var unique:Dictionary={};var firsts:=PackedInt32Array()
                for j in range(pp.size()):
                    var k:=PackedFloat32Array([pp[j].x,pp[j].y,pp[j].z,nn[j].x,nn[j].y,nn[j].z,tt[j*4],tt[j*4+1],tt[j*4+2],tt[j*4+3],uu[j].x,uu[j].y,vv[j].x,vv[j].y,aux[j*4],aux[j*4+1],aux[j*4+2],layers[j]]).to_byte_array().hex_encode()
                    if not unique.has(k):unique[k]=firsts.size();firsts.append(j)
                    ix.append(unique[k])
                var ip:=PackedVector3Array();var ino:=PackedVector3Array();var iu:=PackedVector2Array();var iv:=PackedVector2Array()
                var it:=PackedFloat32Array();var ia:=PackedFloat32Array();var il:=PackedFloat32Array()
                for j in firsts:
                    ip.append(pp[j]);ino.append(nn[j]);iu.append(uu[j]);iv.append(vv[j]);il.append(layers[j])
                    it.append_array(tt.slice(j*4,j*4+4));ia.append_array([aux[j*4],aux[j*4+1],aux[j*4+2],0.0])
                var iar:Array=[];iar.resize(Mesh.ARRAY_MAX)
                iar[Mesh.ARRAY_VERTEX]=ip;iar[Mesh.ARRAY_NORMAL]=ino;iar[Mesh.ARRAY_TANGENT]=it;iar[Mesh.ARRAY_TEX_UV]=iu;iar[Mesh.ARRAY_TEX_UV2]=iv;iar[Mesh.ARRAY_CUSTOM0]=ia;iar[Mesh.ARRAY_CUSTOM1]=il;iar[Mesh.ARRAY_INDEX]=ix
                indexed.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES,iar,[],{},(Mesh.ARRAY_CUSTOM_RGBA_FLOAT << Mesh.ARRAY_FORMAT_CUSTOM0_SHIFT) | (Mesh.ARRAY_CUSTOM_R_FLOAT << Mesh.ARRAY_FORMAT_CUSTOM1_SHIFT))
                indexed.surface_set_material(indexed.get_surface_count()-1,mat)
                var read:Array=indexed.surface_get_arrays(indexed.get_surface_count()-1)
                if read[Mesh.ARRAY_INDEX]!=ix:return {"error":"index drift"}
                for j in range(ix.size()):
                    var k:=ix[j]
                    for attr in [Mesh.ARRAY_VERTEX,Mesh.ARRAY_NORMAL,Mesh.ARRAY_TEX_UV,Mesh.ARRAY_TEX_UV2,Mesh.ARRAY_CUSTOM1]:
                        if read[attr][k]!=actual[attr][j]:return {"error":"indexed attribute drift","attribute":attr}
                    for a0 in range(4):
                        if read[Mesh.ARRAY_TANGENT][4*k+a0]!=actual[Mesh.ARRAY_TANGENT][4*j+a0]:return {"error":"indexed tangent drift"}
                    for a0 in range(3):
                        if read[Mesh.ARRAY_CUSTOM0][4*k+a0]!=actual[Mesh.ARRAY_CUSTOM0][4*j+a0]:return {"error":"indexed chart drift"}
                print("AGL033R11_INDEX_STREAM ",JSON.stringify(Array(ix)))
                print("AGL033R11_VERTEX ",JSON.stringify({"corners":pp.size(),"vertices":ip.size(),"indices":ix.size()}))

                total+=int(pp.size()/3)
            if seen.count(1)!=seen.size():return {"error":"missing face"}
            overrides.append(part.get_surface_override_material(s))
            source_index+=1
            face_offset+=int(ids.size()/3)
        pending.append({"node":part,"original":src,"candidate":indexed,"diagnostic":result,"overrides":overrides,"path":str(car.get_path_to(part))})
    if source_index!=rows.size() or total!=int(manifest.triangles):return {"error":"scene triangle/surface accounting"}
    # Build everything before changing any node. Retain references for rollback.
    for q in pending:
        var part:MeshInstance3D=q.node
        for s in range(part.mesh.get_surface_count()):part.set_surface_override_material(s,null)
        part.mesh=q.candidate
    if snapshot(car)!=original:
        restore(pending)
        return {"error":"hierarchy or transform changed"}
    return {"status":"PASS","triangles":total,"parts":pending,"hierarchy":original,"id_map":id_map}
static func restore(parts:Array) -> void:
    for q in parts:
        var node:MeshInstance3D=q.node
        for s in range(node.mesh.get_surface_count()):node.set_surface_override_material(s,null)
        node.mesh=q.original
        for s in range(q.overrides.size()):node.set_surface_override_material(s,q.overrides[s])
