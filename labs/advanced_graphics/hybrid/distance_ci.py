"""Independent diagnostic of conventional auto-mips at 3 orthographic scales.
Reuses qualified target imports and original material paths. Never alters original gates."""
import json,sys,subprocess,os,hashlib
from pathlib import Path
from hybrid_plan import charts,pack
root=Path(sys.argv[1]).resolve()
godot=Path(sys.argv[2]).resolve()
output=root/'agl003';output.mkdir()
baking=json.loads((root/'current-baking/receipt.json').read_text())
for level in (1,2):
    loc=root/f'current-normal-transfer/transfer-0-{level}'
    prior=json.loads((loc/'receipt.json').read_text())
    if prior['status']!='PASS':raise ValueError('base gate not qualified')
    dest=output/f'lod{level}';dest.mkdir()
    bounds=charts(json.loads((loc/'lit/self-a/frame-audit.json').read_text()))
    (dest/'plans.json').write_text(json.dumps([pack(bounds,d,bc,p) for d in (1,2,3) for bc in (False,True) for p in (512,1024,2048)],indent=2))
    project=loc/'lit/project'
    original=project/'connected_uv2_cross_lod_lit.gd'
    digest=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
    before=digest(original)
    source=original.read_text().replace('filter_linear, repeat_disable','filter_linear_mipmap_anisotropic, repeat_disable')
    for ch in ('albedo','roughness','metallic','ao','normal'):
        source=source.replace(f'textureLod({ch}_tex,UV2,0.0)',f'texture({ch}_tex,UV2)')
    source=source.replace('if args.size()!=6:', 'if args.size()!=7:')
    source=source.replace('        maps[[','        if image.generate_mipmaps(i==4)!=OK:\n            quit(11)\n            return\n        maps[[')
    source=source.replace('cam.size=bounds.size.z*.9','cam.size=bounds.size.z*.9*float(args[6])')
    script=project/'agl003_distance.gd'
    script.write_text(source)
    base=root/f'current-baking/lod{level}/channels/a'
    proxy=baking['levels'][level]['normal']['normal_proxy']
    normal_dir=root/f'current-baking/lod{level}/normal'
    normal=normal_dir/('baseline/a/normal-self.png' if proxy['status']=='NOT_NEEDED' else 'index/candidate/a/normal-self.png')
    if digest(normal)!=proxy['proxy_normal_png_sha256']:raise ValueError('normal source mismatch')
    reference=[base/(c+'.png') for c in ('albedo','roughness','metallic')]+[root/f'current-detail-transfer/ao-lod{level}/a/ao.png',normal]
    cross=[loc/'a/output/padded'/(c+'.png') for c in ('albedo','roughness','metallic','ao','normal')]
    hashes={str(p):digest(p) for p in reference+cross}
    for factor in (1,2,4):
        for route,paths in (('self',reference),('cross',cross)):
            out=dest/f'{route}-{factor}';out.mkdir()
            log=out/'run.log'
            cmd=['xvfb-run','-a',str(godot),'--path',str(project),'--rendering-method','gl_compatibility','--audio-driver','Dummy','--script','res://agl003_distance.gd','--',*map(str,paths),str(out),str(factor)]
            with log.open('wb') as f:subprocess.run(cmd,cwd=project,stdout=f,stderr=subprocess.STDOUT,timeout=120,check=True)
            if len(list(out.glob('v*-*.png')))!=6:raise ValueError('missing diagnostic captures')
    if before!=digest(original) or hashes!={str(p):digest(p) for p in reference+cross}:raise ValueError('input mutation')
print('AGL003_DISTANCE_CAPTURE_COMPLETE (diagnostic only; no mip safety claim)')
