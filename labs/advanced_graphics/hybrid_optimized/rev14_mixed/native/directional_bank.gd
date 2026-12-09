extends RefCounted
static func load_bank(dir:String)->Dictionary:
    var m:Dictionary=JSON.parse_string(FileAccess.get_file_as_string(dir.path_join("manifest.json")))
    var bank:Dictionary={}
    var bytes:=0
    for c in ["col","orm","nor"]:
        var images:Array[Image]=[]
        for i in range(int(m.pages)):
            var raw:=FileAccess.get_file_as_bytes(dir.path_join(c+"-"+str(i)+".raw"))
            var im:=Image.create_from_data(int(m.page_size),int(m.page_size),false,Image.FORMAT_RG8 if c=="nor" else Image.FORMAT_RGBA8,raw)
            if im==null or im.get_data()!=raw:return {}
            images.append(im)
        var tex:=Texture2DArray.new()
        if tex.create_from_images(images)!=OK or tex.has_mipmaps():return {}
        for i in range(images.size()):
            var b:=tex.get_layer_data(i)
            if b==null or b.get_data()!=images[i].get_data():return {}
            bytes+=b.get_data().size()
        bank["tail_"+c]=tex
    var raw:=FileAccess.get_file_as_bytes(dir.path_join("lookup.raw"))
    var lookup:=Image.create_from_data(int(m.metadata_width),int(m.metadata_height),false,Image.FORMAT_RGBAF,raw)
    if lookup==null or lookup.get_data()!=raw:return {}
    var texture:=ImageTexture.create_from_image(lookup)
    if texture.get_image().get_data()!=raw:return {}
    bytes+=raw.size()
    if bytes!=int(m.bytes):return {}
    bank["tail_lookup"]=texture
    print("AGL033R4_TAIL_BANK ",JSON.stringify({"bytes":bytes,"pages":int(m.pages),"maps":3*int(m.pages),"metadata_width":int(m.metadata_width),"exact":true}))
    return bank
