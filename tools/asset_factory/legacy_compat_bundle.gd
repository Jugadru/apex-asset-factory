extends SceneTree
# Diagnostic: replace external texture references by native ImageTexture resources
# using the already imported image payload; do not regenerate or recompress maps.
var textures := {}
var materials := {}
var receipts := []

func _initialize() -> void:
    run.call_deferred()

func embed_material(material: Material) -> bool:
    if material == null or not material is BaseMaterial3D:
        return false
    var mid := material.get_instance_id()
    if materials.has(mid):
        return true
    materials[mid] = true
    for prop in material.get_property_list():
        if int(prop.type) != TYPE_OBJECT:
            continue
        var key := String(prop.name)
        var value: Variant = material.get(key)
        if not value is Texture2D:
            continue
        var source := value as Texture2D
        var id := source.get_instance_id()
        if not textures.has(id):
            var image := source.get_image()
            if image == null or image.is_empty():
                push_error("Texture readback unavailable: " + key)
                return false
            var data := image.get_data()
            var embedded := ImageTexture.create_from_image(image)
            if embedded == null:
                push_error("ImageTexture creation failed: " + key)
                return false
            var check := embedded.get_image()
            if check == null or check.is_empty() or check.get_format() != image.get_format() or check.get_size() != image.get_size() or check.has_mipmaps() != image.has_mipmaps() or check.get_data() != data:
                push_error("ImageTexture readback differs: " + key)
                return false
            embedded.resource_name = source.resource_name
            textures[id] = embedded
            var hash := HashingContext.new()
            hash.start(HashingContext.HASH_SHA256)
            hash.update(data)
            receipts.append({"source":source.resource_path,"format":image.get_format(),"width":image.get_width(),"height":image.get_height(),"mipmaps":image.has_mipmaps(),"bytes":data.size(),"sha256":hash.finish().hex_encode()})
        material.set(key,textures[id])
        if material.get(key) != textures[id]:
            push_error("Texture assignment failed: " + key)
            return false
    return true

func run() -> void:
    var args := OS.get_cmdline_user_args()
    if args.size() != 1:
        quit(2)
        return
    var packed := ResourceLoader.load("res://asset.glb") as PackedScene
    if packed == null:
        quit(3)
        return
    var car := packed.instantiate()
    if car == null:
        quit(3)
        return
    var meshes := car.find_children("*","MeshInstance3D",true,false)
    if meshes.is_empty():
        car.free()
        quit(3)
        return
    for node in meshes:
        var part := node as MeshInstance3D
        if part.mesh == null:
            car.free()
            quit(4)
            return
        for surface in range(part.mesh.get_surface_count()):
            if not embed_material(part.get_active_material(surface)):
                car.free()
                quit(5)
                return
    var result := PackedScene.new()
    if textures.is_empty() or result.pack(car) != OK:
        car.free()
        quit(6)
        return
    if ResourceSaver.save(result,args[0],ResourceSaver.FLAG_BUNDLE_RESOURCES) != OK:
        car.free()
        quit(7)
        return
    car.free()
    var deps := ResourceLoader.get_dependencies(args[0])
    print("APEX_EMBEDDED_TEXTURES ",JSON.stringify({"textures":receipts,"materials":materials.size(),"dependencies":Array(deps),"promotion":"BLOCKED"}))
    quit(0 if deps.is_empty() else 8)
