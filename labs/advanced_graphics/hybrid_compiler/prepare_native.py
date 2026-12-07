import zipfile,json,sys,numpy as np
from pathlib import Path
for f in sys.argv[1:]:
 family=Path(f).stem.split('-')[-1]
 with zipfile.ZipFile(f) as z:
  for lod in (1,2):
   dest=Path('/tmp/agl0031_pages')/f'{family}-{lod}';p=f'current-normal-transfer/transfer-0-{lod}/';r=json.loads(z.read(p+'lit/self-a/frame-audit.json'))
   # All components have local coordinates; BodyShell is the explicitly selected component.
   # 2012 also has BodyShell. Keep all surfaces of that component.
   data=json.loads((dest/'manifest.json').read_text());batches={}
   for t in data['uv_remap']:
    row=r[t['surface']]
    if row['component']!=('Chassis' if family=='2012' else 'BodyShell'):continue
    key=(*t['group'],t['layer']);b=batches.setdefault(key,{'shape':t['group'],'layer':t['layer'],'p':[],'n':[],'t':[],'uv':[],'uv2':[]})
    ids=np.asarray(row['ids']).reshape(-1,3)[t['faces']].ravel();
    for k,src,dim in [('p','p',3),('n','n',3),('t','frames',4),('uv','uv',2)]:b[k].extend(np.asarray(row[src]).reshape(-1,dim)[ids].ravel().tolist())
    b['uv2'].extend(np.asarray(t['uv']).ravel().tolist())
   if not batches:raise ValueError('BodyShell absent')
   (dest/'body.json').write_text(json.dumps(list(batches.values()),separators=(',',':')))
   for c in ('albedo','roughness','metallic','ao','normal'):(dest/('old-'+c+'.png')).write_bytes(z.read(p+'a/output/padded/'+c+'.png'))
