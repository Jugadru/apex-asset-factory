extends SceneTree
const Adapter=preload("res://indexed_cache_audit_adapter.gd")
const Bank=preload("res://directional_bank.gd")
func _initialize():run.call_deferred()
func load_pair(base:String,pair:String)->Dictionary:
    var dir:=base.path_join("pages")
    var m:Dictionary=JSON.parse_string(FileAccess.get_file_as_string(dir.path_join("manifest.json")))
    var rows:Array=JSON.parse_string(FileAccess.get_file_as_string(base.path_join("rows.json")))
    var groups:Dictionary={}
    for p in m.groups:
        var k:String=p.prefix.get_slice("-",0)
        if not groups.has(k):groups[k]=[]
        groups[k].append(p)
    var textures:Dictionary={}
    for k in groups:
        var pages:Array=groups[k]
        pages.sort_custom(func(a,b):return int(a.layer)<int(b.layer))
        var arr:Array=[]
        for c in ["col","orm","nor"]:
            for mip in range(3):
                var images:Array[Image]=[]
                var w:int=int(pages[0].shape[0])>>mip
                var h:int=int(pages[0].shape[1])>>mip
                for p in pages:
                    var bytes:=FileAccess.get_file_as_bytes(dir.path_join(p.prefix+"-"+c+"-"+str(mip)+".raw"))
                    var im:=Image.create_from_data(w,h,false,Image.FORMAT_RG8 if c=="nor" else Image.FORMAT_RGBA8,bytes)
                    if im==null or im.get_data()!=bytes:quit(3);return {}
                    images.append(im)
                var tex:=Texture2DArray.new()
                if tex.create_from_images(images)!=OK or tex.has_mipmaps():quit(4);return {}
                for i in range(images.size()):
                    if tex.get_layer_data(i).get_data()!=images[i].get_data():quit(5);return {}
                arr.append(tex)
        textures[k]=arr
    var scene:=load("res://"+pair+"/asset.glb") as PackedScene
    if scene==null:quit(6);return {}
    var car:=scene.instantiate() as Node3D
    root.add_child(car)
    var bounds:AABB
    var first:=true
    for part:MeshInstance3D in car.find_children("*","MeshInstance3D",true,false):
        var box:=part.global_transform*part.get_aabb()
        bounds=box if first else bounds.merge(box);first=false
    if first:quit(7);return {}
    var res:Dictionary=Adapter.build(car,rows,m,textures,load("res://separable_cached.gdshader"))
    if res.get("status")!="PASS":print("AGL032_SCENE_FAIL ",res);quit(8);return {}
    var bank:=Bank.load_bank(base.path_join("tail"))
    if bank.size()!=4:quit(12);return {}
    var controls:Dictionary={}
    var cm:Dictionary=JSON.parse_string(FileAccess.get_file_as_string(base.path_join("coverage").path_join("manifest.json")))
    var images:Array[Image]=[]
    for layer in range(int(cm.pages)):
        var raw:=FileAccess.get_file_as_bytes(base.path_join("coverage").path_join("coverage-%d.raw"%layer))
        var im:=Image.create_from_data(int(cm.page_size),int(cm.page_size),false,Image.FORMAT_RGBA8,raw)
        if im==null or im.get_data()!=raw:quit(20);return {}
        images.append(im)
    var tex:=Texture2DArray.new()
    if tex.create_from_images(images)!=OK:quit(21);return {}
    for i in range(images.size()):
        if tex.get_layer_data(i).get_data()!=images[i].get_data():quit(22);return {}
    controls["coverage_col"]=tex
    var raw:=FileAccess.get_file_as_bytes(base.path_join("coverage").path_join("coverage_lookup.raw"))
    var lookup:=Image.create_from_data(int(cm.metadata_width),int(cm.metadata_height),false,Image.FORMAT_RGBAF,raw)
    var lookup_tex:=ImageTexture.create_from_image(lookup)
    if lookup_tex.get_image().get_data()!=raw:quit(23);return {}
    controls["coverage_lookup"]=lookup_tex
    var surfaces:=0
    for q in res.parts:
        surfaces+=q.candidate.get_surface_count()
        for i in range(q.candidate.get_surface_count()):
            var mat:ShaderMaterial=q.candidate.surface_get_material(i)
            for k in bank:mat.set_shader_parameter(k,bank[k])
            for k in controls:mat.set_shader_parameter(k,controls[k])
    return {"car":car,"res":res,"bounds":bounds,"surfaces":surfaces}
# Conservative world AABB vs all six camera planes; Godot outward normals.
func visible_box(box:AABB,planes:Array[Plane])->bool:
    for plane in planes:
        var inside:=false
        for k in range(8):
            if plane.distance_to(box.get_endpoint(k))<=0.0001:inside=true;break
        if not inside:return false
    return true
func pack_transform(buf:PackedFloat32Array,k:int,t:Transform3D,id:int)->PackedFloat32Array:
    buf[k]=t.basis.x.x;buf[k+1]=t.basis.y.x;buf[k+2]=t.basis.z.x;buf[k+3]=t.origin.x
    buf[k+4]=t.basis.x.y;buf[k+5]=t.basis.y.y;buf[k+6]=t.basis.z.y;buf[k+7]=t.origin.y
    buf[k+8]=t.basis.x.z;buf[k+9]=t.basis.y.z;buf[k+10]=t.basis.z.z;buf[k+11]=t.origin.z
    buf[k+12]=float(id);buf[k+13]=0.0;buf[k+14]=0.0;buf[k+15]=0.0
    return buf
func identity_mesh(src:ArrayMesh,id:int)->ArrayMesh:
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
func payload(mesh:ArrayMesh)->int:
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
# Only immutable identity copies may enter this pool; active entries are never evicted.
const ACTIVE_LIMIT=24*1024*1024
var retention_limit:int=24*1024*1024
var pool:Dictionary={}
var pool_bytes:int=0
var clock:int=0
var hits:int=0
var misses:int=0
var evictions:int=0
var peak:int=0
var pinned:Dictionary={}
var source_sizes:Dictionary={}
var identity_sizes:Dictionary={}
func evict_until(limit:int)->bool:
    while pool_bytes>limit:
        var victim:String="";var oldest:int=9223372036854775807
        for k in pool:
            if not pinned.has(k) and int(pool[k].stamp)<oldest:
                victim=k;oldest=int(pool[k].stamp)
        if victim.is_empty():return false
        pool_bytes-=int(pool[victim].bytes);pool.erase(victim);evictions+=1
    return true
func acquire(src:ArrayMesh,id:int)->ArrayMesh:
    var key:=str(src.get_rid().get_id())+":"+str(id)
    clock+=1
    if pool.has(key):
        hits+=1;pool[key].stamp=clock;pinned[key]=true
        return pool[key].mesh
    var rid:=src.get_rid().get_id()
    if not identity_sizes.has(rid):
        var size0:=0
        for i in range(src.get_surface_count()):
            var ar:Array=src.surface_get_arrays(i)
            size0+=ar[Mesh.ARRAY_VERTEX].size()*12+ar[Mesh.ARRAY_CUSTOM0].size()*4
            if ar[Mesh.ARRAY_INDEX]!=null:size0+=ar[Mesh.ARRAY_INDEX].size()*4
        identity_sizes[rid]=size0;source_sizes[rid]=payload(src)
    var size:int=identity_sizes[rid]
    if size>ACTIVE_LIMIT or not evict_until(ACTIVE_LIMIT-size):return null
    var mesh:=identity_mesh(src,id)
    if mesh==null or payload(mesh)!=size:return null
    pool[key]={"mesh":mesh,"bytes":size,"stamp":clock};pinned[key]=true
    pool_bytes+=size;peak=maxi(peak,pool_bytes);misses+=1
    return mesh
func trim()->bool:
    pinned.clear()
    return evict_until(retention_limit)

func run():
    var args:=OS.get_cmdline_user_args()
    if args.size()!=3:quit(2);return
    retention_limit=int(args[2])*1024*1024
    if retention_limit<0 or retention_limit>ACTIVE_LIMIT:quit(2);return
    root.size=Vector2i(960,540);root.mesh_lod_threshold=0.0
    var families:Array=[];var names=["2012-1","2012-2","gt-1","gt-2","endurance-1","endurance-2"]
    for pair in names:
        print("AGL033R12_PAIR ",pair)
        var r:=load_pair(args[0].path_join(pair),pair)
        if r.is_empty():quit(36);return
        r["pair"]=pair;r["cars"]=[];r["ids"]=[];families.append(r)
    var car_materials:Array=[];var cars:Array=[]
    for idx in range(40):
        var f:Dictionary=families[idx%6]
        var inst:Node3D=f.car if f.cars.is_empty() else f.car.duplicate()
        if inst!=f.car:root.add_child(inst)
        inst.position=Vector3(float(idx%8)*8,0,float(idx/8)*8)
        f.cars.append(inst);f.ids.append(idx+1);cars.append(inst)
        var id_mat:=ShaderMaterial.new();id_mat.shader=load("res://shared_fragment_id.gdshader");id_mat.set_shader_parameter("mode",-(idx+1));car_materials.append(id_mat)
    var diag:=ShaderMaterial.new();diag.shader=load("res://directional_diagnostic.gdshader")
    var mm_id:=ShaderMaterial.new();mm_id.shader=load("res://car_id_aligned.gdshader");mm_id.set_shader_parameter("instanced",true)
    var proxies:Array=[]
    for f in families:
        for q in f.res.parts:
            var mm:=MultiMesh.new();mm.transform_format=MultiMesh.TRANSFORM_3D;mm.use_custom_data=true;mm.mesh=q.candidate;mm.instance_count=f.cars.size()
            var proxy:=MultiMeshInstance3D.new();proxy.multimesh=mm;root.add_child(proxy);proxy.hide()
            var nodes:Array=[]
            for inst in f.cars:nodes.append(inst.get_node(q.path))
            var buf:=PackedFloat32Array();buf.resize(16*nodes.size())
            proxies.append({"f":f,"q":q,"mm":mm,"proxy":proxy,"nodes":nodes,"buf":buf})
    # Do not retain per-car identity meshes during normal rendering.
    print("AGL033R13_IDENTITY_LAZY")
    var env:=WorldEnvironment.new();env.environment=Environment.new();env.environment.background_mode=Environment.BG_COLOR;env.environment.background_color=Color.BLACK;env.environment.ambient_light_source=Environment.AMBIENT_SOURCE_COLOR;env.environment.ambient_light_color=Color(0.8,0.84,1.0);env.environment.ambient_light_energy=0.45;root.add_child(env)
    var light:=DirectionalLight3D.new();light.rotation_degrees=Vector3(-45,-35,0);light.light_energy=1.5;root.add_child(light)
    var fill:=DirectionalLight3D.new();fill.rotation_degrees=Vector3(-25,145,0);fill.light_energy=0.55;root.add_child(fill)
    var cam:=Camera3D.new();root.add_child(cam);cam.projection=Camera3D.PROJECTION_ORTHOGONAL;cam.current=true
    for amount in [40]:
        for state in range(3):
            for f in families:
                for j in range(f.cars.size()):
                    var id:int=f.ids[j];var inst:Node3D=f.cars[j];var idx:=id-1
                    inst.position=Vector3(float(idx%8)*8,0,float(idx/8)*8)
                    inst.rotation=Vector3(0,float(idx%5)*0.015*state,0)
                    inst.position.y=0.01*sin(float(idx))*state
                    for q in f.res.parts:
                        var part:Node3D=inst.get_node(q.path);part.transform=f.res.hierarchy[q.path]
                        if str(part.name).begins_with("Wheel_"):part.rotate_object_local(Vector3.RIGHT,0.13*float(id)*state)
                        if str(part.name).begins_with("Suspension_"):part.position.y+=0.004*sin(float(id))*state
            cam.position=Vector3(28,40,48);cam.look_at(Vector3(28,0,16));cam.size=85.0 if state<2 else 38.0
            var planes:=cam.get_frustum();var checks:=0;var visible:=0;var all_tri:=0;var culled_tri:=0
            var selected:Dictionary={}
            # Cull whole-car conservative dynamic union, including current articulated geometry.
            for f in families:
                for j in range(f.cars.size()):
                    var id:int=f.ids[j];var inst:Node3D=f.cars[j]
                    if id>amount:continue
                    var box:AABB;var first:=true
                    for q in f.res.parts:
                        var part:MeshInstance3D=inst.get_node(q.path);var bb:AABB=part.global_transform*q.candidate.get_aabb()
                        box=bb if first else box.merge(bb);first=false
                    var yes:=visible_box(box,planes);selected[id]=yes;checks+=1;all_tri+=int(f.res.triangles)
                    if yes:visible+=1;culled_tri+=int(f.res.triangles)
            print("AGL033R12_SELECTION ",JSON.stringify({"amount":amount,"state":state,"ids":selected}))
            for pr in proxies:
                var buf:PackedFloat32Array=pr.buf;var slot:=0
                for j in range(pr.nodes.size()):
                    var id:int=pr.f.ids[j]
                    if not selected.get(id,false):continue
                    var part:Node3D=pr.nodes[j];buf=pack_transform(buf,slot*16,part.global_transform,id);slot+=1
                pr.buf=buf;RenderingServer.multimesh_set_buffer(pr.mm.get_rid(),buf);pr.mm.visible_instance_count=slot
                var slot2:=0
                for j in range(pr.nodes.size()):
                    var id:int=pr.f.ids[j]
                    if not selected.get(id,false):continue
                    if not pr.mm.get_instance_transform(slot2).is_equal_approx(pr.nodes[j].global_transform):quit(37);return
                    if absf(pr.mm.get_instance_custom_data(slot2).r-float(id))>0.001:quit(38);return
                    slot2+=1
            for route in ["ref","mm","adaptive"]:
                for pr in proxies:
                    var use_mm:bool=route=="mm" or (route=="adaptive" and pr.mm.visible_instance_count>=3)
                    pr.proxy.visible=use_mm and pr.mm.visible_instance_count>0
                    for j in range(pr.nodes.size()):
                        var id:int=pr.f.ids[j]
                        pr.nodes[j].visible=(route=="ref" and id<=amount) or (route=="adaptive" and not use_mm and selected.get(id,false))
                for mode in ["lit","mask","chart","triangle","car"]:
                    var is_diag:bool=mode in ["chart","triangle","car"]
                    var allocated:=0;var source_bytes:=0;var minimal_bytes:=0;var begin:=Time.get_ticks_usec()
                    var shared_rids:Dictionary={}
                    var old_hits:=hits;var old_misses:=misses;var old_evictions:=evictions
                    if is_diag:diag.set_shader_parameter("mode",1 if mode=="triangle" else 0)
                    for pr in proxies:
                        pr.mm.mesh=pr.q.diagnostic if (is_diag or mode=="car") else pr.q.candidate
                        pr.proxy.material_override=diag if is_diag else (mm_id if mode=="car" else null)
                        for j in range(pr.nodes.size()):
                            var part:MeshInstance3D=pr.nodes[j];part.mesh=pr.q.diagnostic if (is_diag or mode=="car") else pr.q.candidate
                            part.material_override=diag if is_diag else null
                            var id:int=pr.f.ids[j]
                            if mode=="car":
                                part.visible=(id<=amount) if route=="ref" else selected.get(id,false)
                                if part.visible:
                                    part.mesh=pr.q.diagnostic
                                    part.material_override=car_materials[id-1]
                                    if part.mesh.get_rid()!=pr.q.diagnostic.get_rid():quit(46);return
                                    shared_rids[part.mesh.get_rid().get_id()]=true
                                    allocated+=1
                            else:
                                var use_mm:bool=route=="mm" or (route=="adaptive" and pr.mm.visible_instance_count>=3)
                                part.visible=(route=="ref" and id<=amount) or (route=="adaptive" and not use_mm and selected.get(id,false))
                        if mode=="car":pr.proxy.hide()
                        else:pr.proxy.visible=(route=="mm" or (route=="adaptive" and pr.mm.visible_instance_count>=3)) and pr.mm.visible_instance_count>0
                        for i in range(pr.q.candidate.get_surface_count()):
                            var mat:ShaderMaterial=pr.q.candidate.surface_get_material(i);mat.set_shader_parameter("mask_mode",mode=="mask");mat.set_shader_parameter("recovery_enabled",true)
                    var build_us:=Time.get_ticks_usec()-begin
                    for k in range(4):await process_frame
                    await RenderingServer.frame_post_draw
                    var pic:=root.get_texture().get_image()
                    if pic.save_png(args[1].path_join("mix-%d-%d-%s-%s.png"%[amount,state,route,mode]))!=OK:quit(39);return
                    print("AGL033R12_MIX ",JSON.stringify({"amount":amount,"state":state,"route":route,"mode":mode,"selected":visible,"checked":checks,"triangles_all":all_tri,"triangles_selected":culled_tri,"draws":root.get_render_info(Viewport.RENDER_INFO_TYPE_VISIBLE,Viewport.RENDER_INFO_DRAW_CALLS_IN_FRAME),"primitives":root.get_render_info(Viewport.RENDER_INFO_TYPE_VISIBLE,Viewport.RENDER_INFO_PRIMITIVES_IN_FRAME)}))
                    if mode=="car":
                        for pr in proxies:
                            for part in pr.nodes:part.mesh=pr.q.diagnostic
                        if not trim():quit(45);return
                        print("AGL033R15_SHARED ",JSON.stringify({"amount":amount,"state":state,"route":route,"active_meshes":allocated,"unique_source_rids":shared_rids.size(),"new_identity_meshes":0,"active_bytes":minimal_bytes,"setup_us":build_us,"hits":hits-old_hits,"misses":misses-old_misses,"evictions":evictions-old_evictions,"retained":pool.size(),"retained_bytes":pool_bytes,"peak_bytes":peak,"limit":ACTIVE_LIMIT,"retention_limit":retention_limit}))
    pool.clear();pool_bytes=0
    print("AGL033R15_SHARED_COMPLETE ",JSON.stringify({"hits":hits,"misses":misses,"evictions":evictions,"peak_bytes":peak,"retained_after_clear":pool.size()}))
    print("AGL033R12_MIX_COMPLETE")
    quit()
