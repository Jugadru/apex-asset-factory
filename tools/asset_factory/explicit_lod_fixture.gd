extends SceneTree
const Controller = preload("res://explicit_lod_controller.gd")

func _initialize() -> void:
    call_deferred("run")

func fail(message: String) -> void:
    printerr("LOD_FIXTURE_FAIL ", message)
    quit(1)

func run() -> void:
    var controller := Controller.new()
    root.add_child(controller)
    for i in range(4):
        var level := Node3D.new()
        level.name = "LOD%d" % i
        var mesh := MeshInstance3D.new()
        mesh.mesh = BoxMesh.new()
        level.add_child(mesh)
        controller.add_child(level)
    if not controller.configure():
        fail("configure")
        return
    var sequence: Array[Vector2] = [Vector2(0,0),Vector2(27,0),Vector2(28,1),Vector2(24,1),Vector2(22,0),Vector2(73,2),Vector2(143,3),Vector2(138,3),Vector2(137,2),Vector2(0,0)]
    for sample in sequence:
        if not controller.update_distance(sample.x) or controller.current_level != int(sample.y):
            fail("transition %s" % sample)
            return
        for i in range(4):
            if controller.levels[i].visible != (i == int(sample.y)):
                fail("exclusive visibility")
                return
    if controller.update_distance(-1.0) or controller.update_distance(INF) or controller.current_level != 0:
        fail("invalid distance")
        return
    var incomplete := Controller.new()
    root.add_child(incomplete)
    if incomplete.configure():
        fail("missing level accepted")
        return
    print("APEX_EXPLICIT_LOD_FIXTURE PASS transitions=10 scope=synthetic_meshes")
    quit()
