extends SceneTree
const Inventory = preload("res://batch_inventory.gd")

func _initialize() -> void:
    call_deferred("run")

func run() -> void:
    var args := OS.get_cmdline_user_args()
    if args.size()!=2 or not args[0] in ["gt","monoposto-2012","monoposto-moderno","endurance"]:
        quit(2)
        return
    var family := args[0]
    var contract = JSON.parse_string(FileAccess.get_file_as_string("res://legacy-%s-contract.json" % family))
    if not contract is Dictionary:
        quit(3)
        return
    var levels: Array = []
    var adapter := RenderingServer.get_video_adapter_name()
    if adapter.is_empty() or DisplayServer.get_name()=="headless":
        printerr("Inventory requires real rendering backend (software GL accepted)")
        quit(8)
        return
    for level in 4:
        var scene := load("res://assets/apex-%s-lod%d.glb" % [family,level]) as PackedScene
        if scene==null:
            quit(4)
            return
        var cars: Array[Node3D]=[]
        for i in 40:
            var car := scene.instantiate() as Node3D
            root.add_child(car)
            car.position=Vector3((i%5)*3.25,0,floori(i/5.0)*5.25)
            cars.append(car)
        var profiles := {}
        for profile in ["strict","shadows","shadows_multi_surface"]:
            var result := Inventory.new().scan(cars,contract,profile!="strict",profile=="shadows_multi_surface")
            if result["parts"]<=0 or result["surfaces"]<=0:
                quit(5)
                return
            var rejected := 0
            for value in result["excluded"].values():
                rejected+=int(value)
            if rejected+int(result["technical_candidates"])!=int(result["parts"]):
                quit(6)
                return
            profiles[profile]=result
        levels.append({"level":level,"profiles":profiles})
        for car in cars:
            car.free()
    var f := FileAccess.open(args[1],FileAccess.WRITE)
    if f==null:
        quit(7)
        return
    f.store_string(JSON.stringify({"family":family,"levels":levels,"adapter":adapter,"scope":"read-only imported scene inventory, not renderer measurement","promotion":"BLOCKED"},"  ",true,true))
    f.close()
    print("APEX_BATCH_INVENTORY PASS "+family)
    quit()
