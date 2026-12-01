extends "res://fixture.gd"
## Diagnostic opt-in only, never writes assets or changes the game.
const Groups = preload("res://lod_batch_groups.gd")
const Inventory = preload("res://batch_inventory.gd")
var groups := Groups.new()
var anchor := Node3D.new()
var candidates: Array[MeshInstance3D]=[]
var origins: Array[Vector3]=[]
var batching: bool=false

func abort_lab(message: String) -> void:
    groups.release()
    push_error("APEX_VEHICLE_LAB: "+message)
    quit(1)

func set_pose(step: int) -> void:
    for i in range(cars.size()):
        var car := cars[i]
        var phase := float(step)*.031+float(i)*.17
        car.position=origins[i]+Vector3(sin(phase)*.15,0,cos(phase)*.30)
        car.rotation.y=sin(phase)*.07
        for corner in GT.CORNERS:
            car.apply_wheel_pose(corner,phase, .08*sin(phase), .012*cos(phase))
        if not str(legacy_contract.get("drs_hinge","")).is_empty():
            car.apply_drs(-.16*(1.0+sin(phase)))

func capture() -> Dictionary:
    for i in range(12):
        await RenderingServer.frame_post_draw
    var im := root.get_texture().get_image()
    if im==null or im.is_empty():
        return {}
    var ctx := HashingContext.new()
    if ctx.start(HashingContext.HASH_SHA256)!=OK or ctx.update(im.get_data())!=OK:
        return {}
    return {"sha256":ctx.finish().hex_encode(),"width":im.get_width(),"height":im.get_height(),
            "format":int(im.get_format()),"primitives":int(Performance.get_monitor(Performance.RENDER_TOTAL_PRIMITIVES_IN_FRAME)),
            "draw_calls":int(Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME))}

func bind_current() -> bool:
    candidates.clear()
    var inventory := Inventory.new()
    for car in cars:
        var variant := car.variants[car.level] as Node3D
        for item in variant.find_children("*","MeshInstance3D",true,false):
            var part := item as MeshInstance3D
            if part.is_visible_in_tree() and inventory.protected_reason(part,variant,legacy_contract).is_empty():
                candidates.append(part)
    return groups.bind(anchor,candidates)

func _run() -> void:
    var args := OS.get_cmdline_user_args()
    if args.size()!=5 or not args[0] in ["gt","monoposto-2012","monoposto-moderno","endurance"] or not args[1].is_valid_int() or not args[2] in ["baseline","batch"]:
        abort_lab("invalid arguments")
        return
    asset=args[0]
    var count := int(args[1])
    if count not in [1,10,20,30,40] or not args[3] in ["1","2","3"]:
        abort_lab("invalid count/trial")
        return
    batching=args[2]=="batch"
    if DisplayServer.get_name()=="headless" or RenderingServer.get_video_adapter_name().is_empty():
        abort_lab("graphical renderer required")
        return
    var contract = JSON.parse_string(FileAccess.get_file_as_string("res://legacy-%s-contract.json" % asset))
    if not contract is Dictionary:
        abort_lab("missing contract")
        return
    legacy_contract=contract
    for level in range(4):
        var scene := load("res://assets/apex-%s-lod%d.glb" % [asset,level]) as PackedScene
        if scene==null:
            abort_lab("missing imported scene")
            return
        scenes.append(scene)
    lighting()
    root.add_child(anchor)
    var nrows := ceili(count/5.0)
    var livery := load("res://assets/livery-ember.png") as Texture2D
    if livery==null:
        abort_lab("missing livery")
        return
    for i in range(count):
        var p := Vector3((i%5-2)*3.25,0,(floori(i/5.0)-(nrows-1)/2.0)*5.25)
        var car := add_car(p)
        car.apply_livery(livery,Color("#9b422b") if i%2==0 else Color("#254f80"))
        cars.append(car)
        origins.append(p)
    camera.projection=Camera3D.PROJECTION_ORTHOGONAL
    camera.size=12.0+nrows*2.75
    camera.position=Vector3(12,13,-24)
    camera.look_at(Vector3.ZERO)
    DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
    var captures: Array[Dictionary]=[]
    # Exercise authored LODs at three deterministic checkpoints; release before
    # visibility transitions. Distances are controlled test inputs.
    for checkpoint in range(3):
        groups.release()
        set_pose(checkpoint*17)
        var levels := [0,0,0,0]
        for i in range(cars.size()):
            var car := cars[i]
            if checkpoint==0:
                car.set_level(0)
            else:
                car.update_lod(float([0,22,35,50][(i+checkpoint)%4]))
            levels[car.level]+=1
        if batching and not bind_current():
            abort_lab(groups.error)
            return
        var a: Dictionary=await capture()
        var aa: Dictionary=await capture()
        if a.is_empty() or a!=aa or a["width"]!=1280 or a["height"]!=720:
            abort_lab("unstable A/A or unexpected resolution")
            return
        captures.append({"checkpoint":checkpoint,"levels":levels,"capture":a,
            "groups":groups.batches.size(),"batched_parts":groups.batched_ids.size()})
    # Keep the last mixed LOD membership for a moving-frame workload.
    var frame_ms: Array[float]=[]
    var sync_us: Array[int]=[]
    var calls: Array[int]=[]
    var prims: Array[int]=[]
    var last := Time.get_ticks_usec()
    for i in range(210):
        set_pose(34+i)
        var started := Time.get_ticks_usec()
        if batching and not candidates.is_empty() and not groups.sync_stable(candidates):
            abort_lab(groups.error)
            return
        var elapsed := Time.get_ticks_usec()-started
        await RenderingServer.frame_post_draw
        var now := Time.get_ticks_usec()
        if i>=60:
            frame_ms.append((now-last)/1000.0)
            sync_us.append(elapsed)
            calls.append(int(Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME)))
            prims.append(int(Performance.get_monitor(Performance.RENDER_TOTAL_PRIMITIVES_IN_FRAME)))
        last=now
    var report := {"family":asset,"vehicles":count,"mode":args[2],"trial":int(args[3]),
        "godot":Engine.get_version_info(),"adapter":RenderingServer.get_video_adapter_name(),
        "resolution":[1280,720],"captures":captures,"frame_ms":frame_ms,"sync_us":sync_us,
        "draw_calls":calls,"primitives":prims,"warmup":60,
        "reported_video_bytes":Performance.get_monitor(Performance.RENDER_VIDEO_MEM_USED),
        "reported_texture_bytes":Performance.get_monitor(Performance.RENDER_TEXTURE_MEM_USED),
        "reported_buffer_bytes":Performance.get_monitor(Performance.RENDER_BUFFER_MEM_USED),
        "promotion":"BLOCKED"}
    var before: Dictionary=await capture()
    groups.release()
    var restored: Dictionary=await capture()
    if before.is_empty() or restored.is_empty() or before["sha256"]!=restored["sha256"] or before["primitives"]!=restored["primitives"]:
        abort_lab("rollback visual or primitive mismatch")
        return
    report["rollback"]="PASS"
    var f := FileAccess.open(args[4],FileAccess.WRITE)
    if f==null:
        abort_lab("report write failed")
        return
    f.store_string(JSON.stringify(report,"  ",true,true))
    f.close()
    print("APEX_VEHICLE_LAB PASS")
    quit()
