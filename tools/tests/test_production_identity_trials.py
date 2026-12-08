import struct
import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from asset_factory.production_identity_trials import field_delta,TRIALS,PRE_ATLAS

class ProductionIdentityTrialsTests(unittest.TestCase):
    def test_fixed_experiment(self):
        self.assertEqual(TRIALS,(("default-a",None),("default-b",None),("serial-a",1),("serial-b",1)))
        self.assertEqual(set(PRE_ATLAS),{("gt",1),("endurance",0),("endurance",1)})
    def test_float32_delta(self):
        next_one=struct.unpack("<f",struct.pack("<I",0x3f800001))[0]
        result=field_delta([(1.0,0.0)],[(next_one,-0.0)],"TEXCOORD_0")
        self.assertEqual(result["changed_rows"],1)
        self.assertEqual(result["changed_words"],2)
        self.assertEqual(result["max_abs_delta"],2**-23)
        self.assertEqual(result["status"],"DIFFERENT")
        self.assertEqual(field_delta([(1.0,0.0)],[(1.0,0.0)],"TEXCOORD_0")["status"],"EXACT")
    def test_index_and_count_drift(self):
        self.assertEqual(field_delta([(0,),(1,)],[(1,),(0,)],"indices")["changed_rows"],2)
        self.assertEqual(field_delta([(0,)],[],"indices")["status"],"COUNT_DRIFT")

    def test_archival_repair_provenance(self):
        import hashlib
        from unittest.mock import patch
        from asset_factory import production_identity_trials as t
        mapping={4:("Mirror_L",0,0,1),8:("RearDiffuser",0,0,1)}
        a,b,c,d=[struct.pack("<f",v) for v in (.25,.2500000298023224,.5,.5000000596046448)]
        files={"reference":(b"HEAD"+a+c+b"TAIL",mapping),
               "one":(b"HEAD"+b+c+b"TAIL",mapping),
               "two":(b"HEAD"+a+d+b"TAIL",mapping),
               "recovered":(b"HEAD"+b+d+b"TAIL",mapping)}
        target=hashlib.sha256(files["recovered"][0]).hexdigest()
        with patch.object(t,"uv_offsets",side_effect=lambda path,budget:files[path]):
            r=t.verify_observed_repaired("reference","recovered",["one","two"],1,target)
            self.assertEqual(r["status"],"PASS")
            self.assertEqual(len(r["changed_words"]),2)
            with self.assertRaises(ValueError):
                t.verify_observed_repaired("reference","recovered",["one"],1,target)
            with self.assertRaises(ValueError):
                t.verify_observed_repaired("reference","recovered",["one","two"],1,"0"*64)
            files["recovered"]=(b"FAIL"+b+d+b"TAIL",mapping)
            with self.assertRaises(ValueError):
                t.verify_observed_repaired("reference","recovered",["one","two"],1,hashlib.sha256(files["recovered"][0]).hexdigest())

    def test_mixed_endurance_bounded_exact_recovery(self):
        import hashlib
        import tempfile
        from unittest.mock import patch
        from asset_factory import production_identity_trials as t
        mapping={4+4*i:(f"component-{i//4}",0,i%4,0) for i in range(24)}
        a=b"HEAD"+struct.pack("<I",0x3f800000)*24+b"TAIL"
        b=b"HEAD"+struct.pack("<I",0x3f800001)*24+b"TAIL"
        observations={"a":a,"b":b}
        prior={"groups":[{"layout":t.masked_layout(a,mapping),"attempted":136,
                          "variable_words":[{"offset":o,"corner":k} for o,k in mapping.items()]}]}
        target=bytearray(a)
        target[4:8]=b[4:8]
        target[20:24]=b[20:24]
        with tempfile.TemporaryDirectory() as td, patch.object(t,"uv_offsets",
                side_effect=lambda path,budget:(observations[path],mapping)):
            out=Path(td)/"recovered.glb"
            paths={"a":"a","b":"b"}
            result=t.recover_mixed_endurance(paths,"a",1,hashlib.sha256(target).hexdigest(),out,prior)
            self.assertEqual(result["status"],"PASS")
            self.assertEqual(out.read_bytes(),target)
            self.assertEqual(observations,{"a":a,"b":b})
            with self.assertRaises(FileExistsError):
                t.recover_mixed_endurance(paths,"a",1,hashlib.sha256(target).hexdigest(),out,prior)
            missing=Path(td)/"missing.glb"
            result=t.recover_mixed_endurance(paths,"a",1,"0"*64,missing,prior)
            self.assertEqual(result["status"],"NO_MATCH")
            self.assertEqual(result["attempted"],49728)
            self.assertEqual(result["tiers"],{"1":2688,"2":47040})
            self.assertFalse(missing.exists())
            prior["groups"][0]["attempted"]=20000
            result=t.recover_mixed_endurance(paths,"a",1,"0"*64,missing,prior)
            self.assertEqual(result["status"],"BOUNDED_SKIP")
            self.assertEqual(result["attempted"],0)

    def test_inverse_endurance_observation(self):
        import hashlib
        from asset_factory.production_archived_uv0 import GROUPS,VARIANTS,reverse_endurance_anchor
        offsets={};base=bytearray(b"HEAD")
        for node,mat,start,axis,before,after in GROUPS:
            for row in range(start,start+4):
                offsets[(node,mat,row,axis)]=len(base)
                base.extend(bytes.fromhex(before))
        for _,groups,_,_ in VARIANTS:
            variant=bytearray(base)
            for i in groups:
                node,mat,start,axis,before,after=GROUPS[i]
                for row in range(start,start+4):
                    off=offsets[(node,mat,row,axis)]
                    variant[off:off+4]=bytes.fromhex(after)
            frozen=bytes(variant)
            actual=reverse_endurance_anchor(frozen,offsets,groups)
            self.assertEqual(hashlib.sha256(actual).digest(),hashlib.sha256(base).digest())
            self.assertEqual(bytes(variant),frozen)
            variant[4:8]=b"FAIL"
            with self.assertRaises(ValueError):
                reverse_endurance_anchor(bytes(variant),offsets,groups)

    def test_endurance_exact_target_observed_subset(self):
        import hashlib
        from unittest.mock import patch
        from asset_factory import production_archived_uv0 as t
        offsets={};anchor=bytearray(b"HEAD")
        for node,mat,start,axis,before,after in t.GROUPS:
            for row in range(start,start+4):
                offsets[(node,mat,row,axis)]=len(anchor)
                anchor.extend(bytes.fromhex(before))
        def changed(groups):
            data=bytearray(anchor)
            for i in groups:
                node,mat,start,axis,before,after=t.GROUPS[i]
                for row in range(start,start+4):
                    off=offsets[(node,mat,row,axis)]
                    data[off:off+4]=bytes.fromhex(after)
            return bytes(data)
        raw=bytes(anchor);witness=changed(t.VARIANTS[-1][1]);target=changed(t.EXACT_GROUPS)
        sha=lambda data:hashlib.sha256(data).hexdigest()
        with patch.multiple(t,BASE=sha(raw),LOCAL_WITNESS=sha(witness),EXACT_RAW=sha(target)):
            self.assertEqual(t.exact_endurance_raw(raw,witness,offsets),target)
            self.assertEqual(sha(raw),sha(anchor))
            self.assertEqual(sum(raw[i:i+4]!=target[i:i+4] for i in offsets.values()),16)
            with self.assertRaises(ValueError):
                t.exact_endurance_raw(raw,witness+b"tampered",offsets)
            with self.assertRaises(ValueError):
                t.exact_endurance_raw(raw+b"tampered",witness,offsets)
            bad=dict(offsets);bad[next(iter(bad))]=0
            with self.assertRaises(ValueError):
                t.exact_endurance_raw(raw,witness,bad)
            with patch.object(t,"EXACT_RAW","0"*64),self.assertRaises(ValueError):
                t.exact_endurance_raw(raw,witness,offsets)

    def test_endurance_lod0_authenticated_witness(self):
        import hashlib
        from unittest.mock import patch
        from asset_factory import production_archived_uv0 as t
        groups=t.LOD0_GROUPS+(t.LOD0_ALT_GROUP,)
        offsets={};base=bytearray(b"HEAD")
        for node,mat,start,axis,before,after in groups:
            for row in range(start,start+4):
                offsets[(node,mat,row,axis)]=len(base)
                base.extend(bytes.fromhex(after if node=="SideSkirt_L" else before))
        alt=bytearray(base)
        node,mat,start,axis,before,after=t.LOD0_ALT_GROUP
        for row in range(start,start+4):
            off=offsets[(node,mat,row,axis)]
            alt[off:off+4]=bytes.fromhex(before)
        witness=bytearray(base)
        for node,mat,start,axis,before,after in t.LOD0_GROUPS:
            for row in range(start,start+4):
                off=offsets[(node,mat,row,axis)]
                witness[off:off+4]=bytes.fromhex(after)
        raw,alternate,exact=map(bytes,(base,alt,witness))
        sha=lambda data:hashlib.sha256(data).hexdigest()
        with patch.multiple(t,LOD0_BASE=sha(raw),LOD0_ALT=sha(alternate),LOD0_WITNESS=sha(exact)):
            self.assertEqual(t.reconstruct_lod0_witness(raw,offsets),exact)
            self.assertEqual(t.reconstruct_lod0_witness(alternate,offsets),exact)
            self.assertEqual(t.reconstruct_lod0_witness(exact,offsets),exact)
            self.assertEqual(bytes(base),raw)
            self.assertEqual(bytes(alt),alternate)
            with self.assertRaises(ValueError):
                t.reconstruct_lod0_witness(raw+b"tampered",offsets)
            bad=dict(offsets);bad[next(iter(bad))]=0
            with self.assertRaises(ValueError):
                t.reconstruct_lod0_witness(raw,bad)
            with patch.object(t,"LOD0_WITNESS","0"*64),self.assertRaises(ValueError):
                t.reconstruct_lod0_witness(raw,offsets)


    def test_gt1_archived_native_witness(self):
        import hashlib
        from unittest.mock import patch
        from asset_factory import production_archived_uv0 as t
        offsets={};prior=bytearray(b"HEAD")
        for node,mat,start,axis,before,after in t.GT1_GROUPS:
            for row in range(start,start+4):
                offsets[(node,mat,row,axis)]=len(prior)
                prior.extend(bytes.fromhex(before))
        def changed(indices):
            data=bytearray(prior)
            for i in indices:
                node,mat,start,axis,before,after=t.GT1_GROUPS[i]
                for row in range(start,start+4):
                    off=offsets[(node,mat,row,axis)]
                    data[off:off+4]=bytes.fromhex(after)
            return bytes(data)
        original=bytes(prior);base=changed((1,2,3));serial=changed((2,3));exact=changed((0,1,2,3))
        tail=changed((0,2,3));right=changed((0,));wing=changed((0,1,2))
        sha=lambda data:hashlib.sha256(data).hexdigest()
        with patch.multiple(t,GT1_BASE=sha(base),GT1_SERIAL=sha(serial),
                            GT1_PRIOR=sha(original),GT1_WITNESS=sha(exact),
                            GT1_TAIL=sha(tail),GT1_RIGHT=sha(right),GT1_WING=sha(wing)):
            for raw,n in ((base,4),(serial,8),(original,16),(exact,0),
                          (tail,4),(right,12),(wing,4)):
                self.assertEqual(t.reconstruct_gt1_witness(raw,offsets),exact)
                self.assertEqual(sum(raw[i:i+4]!=exact[i:i+4] for i in offsets.values()),n)
            self.assertEqual(bytes(prior),original)
            with self.assertRaises(ValueError):t.reconstruct_gt1_witness(base+b"tampered",offsets)
            bad=dict(offsets);bad[next(iter(bad))]=0
            with self.assertRaises(ValueError):t.reconstruct_gt1_witness(base,bad)
            with patch.object(t,"GT1_WITNESS","0"*64),self.assertRaises(ValueError):
                t.reconstruct_gt1_witness(base,offsets)

    def test_2012_lod0_archived_native_witness(self):
        import hashlib
        from unittest.mock import patch
        from asset_factory import production_archived_uv0 as t
        offsets={};source=bytearray(b"HEAD");target=bytearray(b"HEAD")
        for node,mat,start,count,axis,before,after in t.A12_LOD0_GROUPS:
            for row in range(start,start+count):
                offsets[(node,mat,row,axis)]=len(source)
                source.extend(bytes.fromhex(before));target.extend(bytes.fromhex(after))
        raw,exact=bytes(source),bytes(target)
        sha=lambda data:hashlib.sha256(data).hexdigest()
        self.assertEqual(len(offsets),94)
        with patch.multiple(t,A12_LOD0_SOURCE=sha(raw),A12_LOD0_TARGET=sha(exact)):
            self.assertEqual(t.reconstruct_2012_lod0(raw,offsets),exact)
            self.assertEqual(t.reconstruct_2012_lod0(exact,offsets),exact)
            self.assertEqual(bytes(source),raw)
            self.assertEqual(sum(raw[o:o+4]!=exact[o:o+4] for o in offsets.values()),94)
            with self.assertRaises(ValueError):t.reconstruct_2012_lod0(raw+b"tampered",offsets)
            bad=dict(offsets);bad[next(iter(bad))]=0
            with self.assertRaises(ValueError):t.reconstruct_2012_lod0(raw,bad)
            with patch.object(t,"A12_LOD0_TARGET","0"*64),self.assertRaises(ValueError):
                t.reconstruct_2012_lod0(raw,offsets)
