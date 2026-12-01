extends SceneTree
func _initialize() -> void:
    call_deferred("run")
func run() -> void:
    var args := OS.get_cmdline_user_args()
    if args.size() != 1:
        quit(2)
        return
    var scene := load("res://asset.glb") as PackedScene
    if scene == null or FileAccess.file_exists(args[0]):
        quit(3)
        return
    var car := scene.instantiate()
    var seen := {}
    var textures := {}
    for item in car.find_children("*","MeshInstance3D",true,false):
        var mesh := item as MeshInstance3D
        for s in range(mesh.mesh.get_surface_count()):
            var mat := mesh.get_active_material(s) as BaseMaterial3D
            if mat == null:
                car.free()
                quit(6)
                return
            if seen.has(mat):
                continue
            seen[mat] = true
            for prop in mat.get_property_list():
                if int(prop.usage) & PROPERTY_USAGE_STORAGE == 0 or int(prop.type) != TYPE_OBJECT:
                    continue
                var value: Variant = mat.get(prop.name)
                if not value is Texture2D:
                    continue
                var tex := value as Texture2D
                if not textures.has(tex):
                    var img := tex.get_image()
                    if img == null or img.is_empty():
                        car.free()
                        quit(7)
                        return
                    var copy := ImageTexture.create_from_image(img)
                    var check := copy.get_image()
                    if check == null or check.get_format() != img.get_format() or check.get_size() != img.get_size() or check.has_mipmaps() != img.has_mipmaps() or check.get_data() != img.get_data():
                        car.free()
                        quit(8)
                        return
                    textures[tex] = copy
                mat.set(prop.name,textures[tex])
    var packed := PackedScene.new()
    var ok := not textures.is_empty() and packed.pack(car) == OK and ResourceSaver.save(packed,args[0],ResourceSaver.FLAG_BUNDLE_RESOURCES) == OK
    car.free()
    print("APEX_COMPAT_BUNDLE ","PASS" if ok else "FAIL"," textures=",textures.size())
    quit(0 if ok else 4)
