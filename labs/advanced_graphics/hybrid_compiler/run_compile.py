import numpy as np,json,zipfile,sys,hashlib,time
from pathlib import Path
from hybrid_compile import chart_raster,layout,compile_group,load_pair,CHANNELS

def sha(a):return hashlib.sha256(a.tobytes()).hexdigest()
def run(z,lod,dest):
    rows,r,maps=load_pair(z,lod);labels,charts,conflicts,boundary=chart_raster(rows);mask=maps['normal'][...,3]>127
    if not np.array_equal(labels>0,mask) or conflicts or boundary or len(charts)!=r['chart_count']:raise ValueError('ownership coverage')
    for c,a in maps.items():
        if not np.array_equal(a[...,3]>127,mask):raise ValueError('channel coverage '+c)
    tiles,groups=layout(charts);dest.mkdir(parents=True,exist_ok=False);receipts=[];total=0;bytes0=0;remap=[];rng=np.random.default_rng(301)
    for shape,layers in sorted(groups.items()):
        for i,ts in enumerate(layers):
            levels,n=compile_group(shape,ts,labels,maps,2);total+=n
            sample=[]
            for t in ts:
                x,y,w,h=t['rect'];x0,y0,x1,y1=t['box'];g=t['guard'];uv=np.asarray(rows[t['surface']]['uv']).reshape(-1,2);faces=np.asarray(rows[t['surface']]['ids']).reshape(-1,3)[t['faces']];old=uv[faces];new=(old*2048+np.array([x+g-x0,y+g-y0]))/np.array(shape)
                if not np.allclose((new*np.array(shape)-np.array([x+g-x0,y+g-y0]))/2048,old,atol=1e-13):raise ValueError('UV inverse')
                remap.append({'chart':t['chart'],'surface':t['surface'],'faces':t['faces'],'group':list(shape),'layer':i,'uv':new.tolist()})
                # One point per chart, native round-trip checks all five channels.
                yy,xx=np.nonzero(labels[y0:y1,x0:x1]==t['chart']);k=rng.integers(len(xx));px=int(x+g+xx[k]);py=int(y+g+yy[k]);sample.append({'chart':t['chart'],'x':px,'y':py,'expected':{c:maps[c][y0+yy[k],x0+xx[k]].tolist() for c in CHANNELS}})
            prefix=f'{shape[0]}x{shape[1]}-{i}';hashes={}
            for c,chain in levels.items():
                # Godot requires a complete chain; tail is poisoned, shader caps LOD at 2.
                w,h=shape;full=list(chain)
                while full[-1].shape[:2]!=(1,1):
                    h0,w0=full[-1].shape[:2];full.append(np.zeros((max(1,h0//2),max(1,w0//2),4),np.uint8))
                payload=b''.join(a.tobytes() for a in full);bytes0+=len(payload);(dest/f'{prefix}-{c}.raw').write_bytes(payload);hashes[c]=hashlib.sha256(payload).hexdigest()
                for s in sample:
                    if chain[0][s['y'],s['x']].tolist()!=s['expected'][c]:raise ValueError('assembled page drift')
            receipts.append({'shape':list(shape),'layer':i,'prefix':prefix,'samples':sample,'sha256':hashes,'texels':n})
    if total!=int(mask.sum()) or sum(len(t['faces']) for t in tiles)!=sum(len(r['ids'])//3 for r in rows):raise ValueError('coverage')
    data={'status':'PASS','texels':total,'charts':len(tiles),'triangles':sum(len(r['ids'])//3 for r in rows),'pages':len(receipts),'bytes':bytes0,'depth':2,'layers':receipts,'uv_remap':remap}
    (dest/'manifest.json').write_text(json.dumps(data,separators=(',',':')));return {k:v for k,v in data.items() if k not in ('layers','uv_remap')}
if __name__=='__main__':
    output=Path(sys.argv[1]);results=[]
    for f in sys.argv[2:]:
        family=Path(f).stem.split('-')[-1]
        with zipfile.ZipFile(f) as z:
            for lod in (1,2):
                start=time.monotonic();r=run(z,lod,output/f'{family}-{lod}');r.update(family=family,lod=lod,seconds=round(time.monotonic()-start,3));results.append(r);print(json.dumps(r),flush=True)
                (output/'summary.json').write_text(json.dumps(results,indent=2))
