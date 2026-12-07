extends SceneTree
func _initialize():
    call_deferred("run")
func run():
    var args:=OS.get_cmdline_user_args()
    var files:=DirAccess.get_files_at(args[0])
    var rows:Array=[]
    for f in files:
        if not f.ends_with(".png"):continue
        var im:=Image.load_from_file(args[0].path_join(f))
        var normal:=f.contains("-normal")
        var e:=im.generate_mipmaps(normal)
        if e!=OK:quit(2);return
        var before:=im.get_data().size()
        var fmt:=Image.COMPRESS_S3TC if normal else Image.COMPRESS_BPTC
        e=im.compress(fmt,Image.COMPRESS_SOURCE_NORMAL if normal else Image.COMPRESS_SOURCE_GENERIC)
        var actual:=im.get_format()
        var size:=im.get_data().size()
        if e!=OK or not im.is_compressed():
            rows.append({"file":f,"error":e,"format":actual});continue
        e=im.decompress()
        if e!=OK:quit(3);return
        if im.save_png(args[1].path_join(f))!=OK:quit(4);return
        rows.append({"file":f,"format":actual,"format_bc5":Image.FORMAT_RGTC_RG,"format_bc7":Image.FORMAT_BPTC_RGBA,"raw_bytes":before,"compressed_bytes":size})
    var out:=FileAccess.open(args[1].path_join("receipt.json"),FileAccess.WRITE)
    out.store_string(JSON.stringify(rows));out.close()
    quit()
