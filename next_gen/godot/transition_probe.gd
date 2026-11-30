extends "res://fixture.gd"

func _run() -> void:
	var args := OS.get_cmdline_user_args()
	var out := args[0]
	for level in 4:
		var scene := load("res://assets/apex-%s-lod%d.glb" % [args[1],level]) as PackedScene
		if scene == null:
			quit(2)
			return
		scenes.append(scene)
	var inst := add_car(Vector3.ZERO)
	var durations: Array[int] = []
	for i in 4000:
		var begin := Time.get_ticks_usec()
		inst.update_lod(75.0 if i % 2 == 0 else 0.0)
		durations.append(Time.get_ticks_usec() - begin)
		if inst.level != (3 if i % 2 == 0 else 0):
			quit(2)
			return
	durations.sort()
	write_json(out, {"sample_count":durations.size(), "unit":"microseconds",
		"scope":"CPU submission for one live vehicle, excluding GPU frame completion",
		"p50":(durations[1999]+durations[2000])/2.0, "p95":durations[3799]})
	quit()
