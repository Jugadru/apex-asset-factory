"""REV14 mixed-grid independent visual/payload qualification. No runtime integration."""
import hashlib, json, os, shutil, subprocess, sys, zipfile
from pathlib import Path
import numpy as np
from PIL import Image
H=Path(__file__).resolve().parent
PAIRS=('2012-1','2012-2','gt-1','gt-2','endurance-1','endurance-2')
ARCHIVE_HASHES={'2012':'fef3be5ab861e5f82bf0eec04ad894608bd2bb6606babc96353cb5dc56131fa9','gt':'dbdde10b4634bc8bfc38d2e5ba7b9528b9f277851a9f3e999024f3fff085a1f4','endurance':'390732687443c4b440a409feff2c6c90874389f92e2b4695cf298a90b87e00b5'}
EXPECTED={10:562,20:1126,40:2202}
def digest(p):return hashlib.file_digest(p.open('rb'),'sha256').hexdigest()
def img(p):return np.array(Image.open(p).convert('RGB'))
def decode(a,mask):
    if not np.array_equal(a.max(2)>0,mask):raise ValueError('coverage')
    q=a[mask].astype(np.int32);d=np.rint((q-48)/6).astype(np.int32)
    if not np.all((d>=0)&(d<=31)&(np.abs(q-(48+6*d))<=2)):raise ValueError('palette')
    return d@np.array([1,32,1024])
def records(p,mark):return [json.loads(s[len(mark):]) for s in (p/'run.log').read_text().splitlines() if s.startswith(mark)]
def clean_log(p,mark):
    s=(p/'run.log').read_text();assert mark in s and 'ERROR:' not in s
    return s
def audit(archives,ref,a,b,reflection):
    maps={}
    for pair in PAIRS:
        f,l=pair.rsplit('-',1)
        with zipfile.ZipFile(archives/f'agl033rev10-{f}.zip') as z:
            m=json.loads(z.read(f'uv2-intelligent-projection-{f}/agl033r3/lod{l}/a/ids.json'))
            maps[pair]={int(q['face_offset'])+int(t)+1:int(q['chart']) for q in m for t in q['faces']}
    exact=aa=groups=common=0;receipts=[]
    for n in (10,20,40):
        p,q,t=ref(n),a(n),b(n)
        for k in (p,q,t):
            clean_log(k,'AGL033R12_MIX_COMPLETE')
            counts=records(k,'AGL033R11_VERTEX ')
            assert sum(x['vertices'] for x in counts)==49387 and sum(x['corners'] for x in counts)==113568
            assert len(list(k.glob('*.png')))==45
        for k in (q,t):
            rows=records(k,'AGL033R14_POOL ');end=records(k,'AGL033R14_POOL_COMPLETE ')
            assert len(rows)==9 and len(end)==1
            assert len({(x['state'],x['route']) for x in rows})==9
            for i,x in enumerate(rows):
                assert x['active_meshes']==EXPECTED[n] and x['hits']+x['misses']==x['active_meshes']
                assert x['active_bytes']==x['retained_bytes'] and 0<x['active_bytes']<=x['limit']==24*1024*1024
                assert x['retained_bytes']<=x['retention_limit']==24*1024*1024
                assert x['peak_bytes']<=x['limit'] and x['evictions']==0
                assert x['misses']==(EXPECTED[n] if i==0 else 0)
            assert end[0]['hits']==8*EXPECTED[n] and end[0]['misses']==EXPECTED[n] and end[0]['retained_after_clear']==0
            receipts.append(dict(grid=n,trial=k.name,records=rows,final=end[0]))
        for state in range(3):
            for route in ('ref','mm','adaptive'):
                base=f'mix-{n}-{state}-{route}-';ims={}
                for mode in ('lit','mask','chart','triangle','car'):
                    name=base+mode+'.png';x=img(q/name);ims[mode]=x
                    assert np.array_equal(x,img(p/name)) and np.array_equal(x,img(q/f'mix-{n}-{state}-ref-{mode}.png'))
                    assert (q/name).read_bytes()==(t/name).read_bytes();exact+=1;aa+=1
                mask=ims['mask'].max(2)>127;cars,charts,tri=[decode(ims[m],mask) for m in ('car','chart','triangle')]
                assert mask.any() and np.all((cars>=1)&(cars<=n))
                for car in np.unique(cars):
                    s=cars==car;lookup=maps[PAIRS[(int(car)-1)%6]]
                    assert all(lookup.get(int(y))==int(x) for x,y in np.unique(np.stack((charts[s],tri[s]),1),axis=0))
                groups+=1;common+=int(mask.sum())
    assert (exact,aa,groups,common)==(135,135,27,375243)
    clean_log(reflection,'AGL033R14_REFLECTION_COMPLETE');positive=[]
    for mode in ('marker','emissive_car','original_car'):
        x=img(reflection/f'{mode}-all.png');diff={k:int(np.any(x!=img(reflection/f'{mode}-{k}.png'),axis=2).sum()) for k in ('camera_only','restore','repeat','probe_off')}
        assert diff['camera_only']>0 and diff['probe_off']>0 and diff['restore']==diff['repeat']==0
        positive.append(dict(mode=mode,**diff))
    return dict(status='PASS',exact=exact,aa=aa,groups=groups,common=common,reflection=positive,receipts=receipts,promotion='BLOCKED',scope='mixed-grid identity and payload, not performance or GPU approval')
def run(cmd,cwd,log,timeout=240):
    env=dict(os.environ,LIBGL_ALWAYS_SOFTWARE='1',OPENBLAS_NUM_THREADS='1')
    with log.open('w') as f:
        r=subprocess.run(list(map(str,cmd)),cwd=cwd,env=env,stdout=f,stderr=subprocess.STDOUT,timeout=timeout)
    if r.returncode or 'ERROR:' in log.read_text():raise RuntimeError(f'failed {log}: {r.returncode}')
def main(archives,godot,w):
    # Existing compiler sources are pinned on the parent branch; no downloads of third-party code.
    sys.path[:0]=[str(H.parent),str(H.parent.parent/'hybrid_compiler')]
    from prepare_local import prepare
    from coverage_color import compile_color
    w.mkdir(parents=True,exist_ok=False);project=w/'project';project.mkdir();out=w/'results';out.mkdir()
    source_hashes=json.loads((H/'source_hashes.json').read_text())
    for n,h in source_hashes.items():assert digest(H/n)==h,n
    for f,h in ARCHIVE_HASHES.items():assert digest(archives/f'agl033rev10-{f}.zip')==h,f
    for pair in PAIRS:
        f,l=pair.rsplit('-',1);p=w/pair;zpath=archives/f'agl033rev10-{f}.zip'
        prepare(zpath,f,int(l),p)
        with zipfile.ZipFile(zpath) as z:
            prefix=f'uv2-intelligent-projection-{f}/';c=compile_color(z,prefix,int(l),p/'tail',p/'coverage')
            r=json.loads(z.read(prefix+f'agl033r9-separable/lod{l}/receipt.json'))
            assert r['status']=='PASS' and c['files']==r['coverage']['files']
            assert json.loads((p/'tail/manifest.json').read_text())['files']==r['tail']['files']
        dest=project/pair;dest.mkdir();shutil.copyfile(p/'project/asset.glb',dest/'asset.glb')
    shutil.copyfile(w/'2012-1/project/project.godot',project/'project.godot')
    for p in (H/'native').iterdir():
        if p.suffix in ('.gd','.gdshader'):shutil.copyfile(p,project/p.name)
    for n in (10,20):
        for kind in ('mixed_lazy','mixed_pool_fast'):
            s=(project/f'{kind}_40_scene.gd').read_text();assert s.count('for amount in [40]:')==1 and s.count('for idx in range(40):')==1
            s=s.replace('for amount in [40]:',f'for amount in [{n}]:').replace('for idx in range(40):',f'for idx in range({n}):')
            (project/f'{kind}_{n}_scene.gd').write_text(s)
    run([godot,'--headless','--path',project,'--editor','--import'],project,out/'import.log')
    for pair in PAIRS:
        imp=project/pair/'asset.glb.import';s=imp.read_text();s=s.replace('meshes/generate_lods=true','meshes/generate_lods=false');assert 'meshes/generate_lods=false' in s and 'meshes/force_disable_compression=true' in s;imp.write_text(s)
    run([godot,'--headless','--path',project,'--editor','--import'],project,out/'import-fixed.log')
    def native(script,cap,extra=()):
        cap.mkdir();run(['xvfb-run','-a',godot,'--path',project,'--rendering-method','gl_compatibility','--audio-driver','Dummy','--script','res://'+script,'--',w,cap,*extra],project,cap/'run.log')
    for n in (10,20,40):
        native(f'mixed_lazy_{n}_scene.gd',out/f'ref-{n}')
        for k in ('a','b'):native(f'mixed_pool_fast_{n}_scene.gd',out/f'pool-{n}-{k}',('24',))
    native('reflection_probe_scene.gd',out/'reflection')
    receipt=audit(archives,lambda n:out/f'ref-{n}',lambda n:out/f'pool-{n}-a',lambda n:out/f'pool-{n}-b',out/'reflection')
    (w/'receipt.json').write_text(json.dumps(receipt,indent=2));print('mixed independent visual/payload PASS')
if __name__=='__main__':main(*map(lambda x:Path(x).resolve(),sys.argv[1:4]))
