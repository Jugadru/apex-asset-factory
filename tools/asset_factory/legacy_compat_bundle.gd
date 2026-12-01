extends SceneTree
# Diagnostic only: persist exact imported resources without rewriting geometry.
func _initialize() -> void:
    run.call_deferred()

func run() -> void:
    var args := OS.get_cmdline_user_args()
    if args.size() != 1:
        quit(2)
        return
    var packed := ResourceLoader.load("res://asset.glb") as PackedScene
    if packed == null:
        quit(3)
        return
    quit(0 if ResourceSaver.save(packed,args[0],ResourceSaver.FLAG_BUNDLE_RESOURCES) == OK else 4)
