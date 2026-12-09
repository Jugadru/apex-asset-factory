"""REV15: shared diagnostic geometry; historical mixed pool stays mandatory."""
import json,sys,shutil
from pathlib import Path
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'rev14_mixed'))
from mixed_ci import digest,img,decode,records,clean_log,run,PAIRS,ARCHIVE_HASHES,EXPECTED
import zipfile

def audit(archives,ref,a,b):
    maps={}
    for pair in PAIRS:
        f,l=pair.rsplit('-',1)
        with zipfile.ZipFile(archives/f'agl033rev10-{f}.zip') as z:
            m=json.loads(z.read(f'uv2-intelligent-projection-{f}/agl033r3/lod{l}/a/ids.json'))
            maps[pair]={int(q['face_offset'])+int(t)+1:int(q['chart']) for q in m for t in q['faces']}
    exact=aa=groups=common=0;receipts=[]
    for n in (10,20,40):
        p,q,t=ref(n),a(n),b(n)
        for cap in (p,q,t):
            clean_log(cap,'AGL033R12_MIX_COMPLETE')
            counts=records(cap,'AGL033R11_VERTEX ')
            assert sum(x['vertices'] for x in counts)==49387 and sum(x['corners'] for x in counts)==113568
            assert len(list(cap.glob('*.png')))==45
        for cap in (q,t):
            rows=records(cap,'AGL033R15_SHARED ');end=records(cap,'AGL033R15_SHARED_COMPLETE ')
            assert len(rows)==9 and len(end)==1 and len({(x['state'],x['route']) for x in rows})==9
            assert all(x['active_meshes']==EXPECTED[n] and x['unique_source_rids']==328 and x['new_identity_meshes']==0 and x['peak_bytes']==0 for x in rows)
            assert end[0]['misses']==0 and end[0]['retained_after_clear']==0
            receipts.append(dict(grid=n,trial=cap.name,records=rows))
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
    return dict(status='PASS',exact=exact,aa=aa,groups=groups,common=common,receipts=receipts,promotion='BLOCKED',scope='shared diagnostic geometry only; no performance or GPU approval')

def main(archives,godot,w):
    old=json.loads((w/'receipt.json').read_text());assert old['status']=='PASS' and old['exact']==old['aa']==135 and old['common']==375243
    for f,h in ARCHIVE_HASHES.items():assert digest(archives/f'agl033rev10-{f}.zip')==h
    for n,h in {'mixed_shared_fragment_scene.gd':'fb7d591d2322a666b5a44e9c4e0e261d700374f1613180e00572127f7465cedf','shared_fragment_id.gdshader':'f431f5c7c059c82dee54fd05d70a753dd4f099758a9ad4cff40e51d54602ed15'}.items():
        assert digest(HERE/n)==h;shutil.copyfile(HERE/n,w/'project'/n)
    src=(HERE/'mixed_shared_fragment_scene.gd').read_text()
    out=w/'shared';out.mkdir();project=w/'project'
    for n in (10,20,40):
        assert src.count('for amount in [40]:')==1 and src.count('for idx in range(40):')==1
        name=f'mixed_shared_fragment_{n}_scene.gd'
        (project/name).write_text(src.replace('for amount in [40]:',f'for amount in [{n}]:').replace('for idx in range(40):',f'for idx in range({n}):'))
        for trial in ('a','b'):
            cap=out/f'shared-{n}-{trial}';cap.mkdir()
            run(['xvfb-run','-a',godot,'--path',project,'--rendering-method','gl_compatibility','--audio-driver','Dummy','--script','res://'+name,'--',w,cap,'24'],project,cap/'run.log')
    receipt=audit(archives,lambda n:w/'results'/f'pool-{n}-a',lambda n:out/f'shared-{n}-a',lambda n:out/f'shared-{n}-b')
    (out/'receipt.json').write_text(json.dumps(receipt,indent=2));print('REV15 shared identity qualification PASS')
if __name__=='__main__':main(*map(lambda x:Path(x).resolve(),sys.argv[1:4]))
