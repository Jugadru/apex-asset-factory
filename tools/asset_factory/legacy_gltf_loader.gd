@tool
extends RefCounted

# Decode the embedded PNG once per glTF image and generate the same default
# mip chain as the historical editor. Works in headless staging as well.
static func load_car(path: String) -> Node:
    var doc := GLTFDocument.new()
    doc.texture_map_mode = GLTFDocument.TEXTURE_MAP_MODE_DO_NOT_REMAP
    var state := GLTFState.new()
    state.handle_binary_image = GLTFState.HANDLE_BINARY_IMAGE_MODE_EMBED_AS_UNCOMPRESSED
    if doc.append_from_file(path, state, 8 | 64) != OK:
        return null
    var json := state.json
    var cache := {}
    var materials := state.materials
    for i in json.materials.size():
        var material = materials[i]
        var desc = json.materials[i]
        var pbr = desc.pbrMetallicRoughness
        var bindings = {"albedo_texture": pbr.baseColorTexture.index,
                        "normal_texture": desc.normalTexture.index,
                        "roughness_texture": pbr.metallicRoughnessTexture.index,
                        "metallic_texture": pbr.metallicRoughnessTexture.index}
        for prop in bindings:
            var image_id: int = json.textures[bindings[prop]].source
            if not cache.has(image_id):
                var source = json.images[image_id]
                if source.mimeType != "image/png":
                    return null
                var view = json.bufferViews[source.bufferView]
                var start := int(view.get("byteOffset", 0))
                var buffer: PackedByteArray = state.buffers[view.buffer]
                var image := Image.new()
                if image.load_png_from_buffer(buffer.slice(start, start + int(view.byteLength))) != OK or image.generate_mipmaps() != OK:
                    return null
                cache[image_id] = ImageTexture.create_from_image(image)
            material.set(prop, cache[image_id])
    return doc.generate_scene(state)
