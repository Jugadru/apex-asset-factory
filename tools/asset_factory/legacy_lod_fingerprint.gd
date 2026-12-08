@tool
extends RefCounted
static func of(surface: Dictionary) -> String:
    var h := HashingContext.new()
    h.start(HashingContext.HASH_SHA256)
    for field in ["vertex_data","attribute_data","skin_data","index_data"]:
        var bytes: PackedByteArray = surface.get(field,PackedByteArray())
        h.update(var_to_bytes(bytes.size()))
        if not bytes.is_empty():
            h.update(bytes)
    return h.finish().hex_encode()
