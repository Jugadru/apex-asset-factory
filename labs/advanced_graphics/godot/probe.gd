extends SceneTree
func _initialize():
    var n = Vector3(0,0,1)
    var t = Vector3(1,0,0)
    var v = Vector3(0.3,0.4,sqrt(0.75))
    var a = t*v.x + n.cross(t)*v.y + n*v.z
    var b = t*v.x - n.cross(t)*v.y + n*v.z
    if abs(a.length()-1.0)>0.00001 or abs(b.length()-1.0)>0.00001 or abs(a.y+b.y)>0.00001:
        quit(1)
        return
    print("AGL_GODOT_FRAME_CONTROL PASS")
    quit(0)
