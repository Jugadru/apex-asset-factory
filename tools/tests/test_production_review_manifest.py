import sys
import struct
import copy
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from asset_factory.production_review_manifest import validate_levels,validate_material_uv0,inspect_review_glb
from asset_factory.material_factory import glb,png
from asset_factory.authored_mesh_contract import unpack

def rows():
    return [{"level":i,"triangles":n,"status":"PASS","normal":{"status":"PASS"},
             "fidelity_gate":{"status":"PASS"},"channels":{"status":"PASS"}}
            for i,n in enumerate((100,80,60))]

class ProductionReviewTests(unittest.TestCase):
    def test_valid_ladder(self):
        validate_levels(rows())
    def test_reject_incomplete_and_overbudget(self):
        for data in (rows()[:2],rows()[::-1],rows()[:2]+[rows()[2]|{"triangles":76}]):
            with self.assertRaises(ValueError):validate_levels(data)
    def test_reject_unqualified(self):
        for key in ("normal","fidelity_gate","channels"):
            data=rows();data[1][key]={"status":"FAIL"}
            with self.assertRaises(ValueError):validate_levels(data)
    def test_material_route(self):
        validate_material_uv0({"materials":[{"normalTexture":{"index":0}}]})
        for tex in ({"index":0,"texCoord":1},{"index":0,"extensions":{"KHR_texture_transform":{"texCoord":1}}}):
            with self.assertRaises(ValueError):validate_material_uv0({"materials":[{"normalTexture":tex}]})
        with self.assertRaises(ValueError):validate_material_uv0({"materials":[{}]})

def fixture():
    # Real GLB container with indexed geometry, both UV layers, explicit
    # VEC4 tangents and embedded PNG, exactly the fields the old reader rejects.
    d={"asset":{"version":"2.0"},"scene":0,"scenes":[{"nodes":[0]}],
       "nodes":[{"name":"Body","mesh":0}],"meshes":[{"primitives":[]}],
       "materials":[{"name":"paint","pbrMetallicRoughness":{"baseColorTexture":{"index":0},
         "metallicRoughnessTexture":{"index":0}},"normalTexture":{"index":0}}],
       "buffers":[{}],"bufferViews":[],"accessors":[],"images":[],
       "textures":[{"source":0,"sampler":0}],"samplers":[{}]}
    b=bytearray()
    def view(raw):
        b.extend(bytes((-len(b))%4));i=len(d["bufferViews"])
        d["bufferViews"].append({"buffer":0,"byteOffset":len(b),"byteLength":len(raw)})
        b.extend(raw);return i
    def access(values,kind,ctype,fmt):
        i=len(d["accessors"]);v=view(b"".join(struct.pack("<"+fmt,*r) for r in values))
        d["accessors"].append({"bufferView":v,"componentType":ctype,"type":kind,"count":len(values)})
        return i
    p=access([(0,0,0),(1,0,0),(0,1,0)],"VEC3",5126,"3f")
    n=access([(0,0,1)]*3,"VEC3",5126,"3f")
    t=access([(1,0,0,1)]*3,"VEC4",5126,"4f")
    uv=access([(0,0),(1,0),(0,1)],"VEC2",5126,"2f")
    ids=access([(0,),(1,),(2,)],"SCALAR",5123,"H")
    d["meshes"][0]["primitives"]=[{"attributes":{"POSITION":p,"NORMAL":n,"TANGENT":t,"TEXCOORD_0":uv,"TEXCOORD_1":uv},"indices":ids,"material":0}]
    d["images"]=[{"bufferView":view(png(1,bytes([128,128,255]))),"mimeType":"image/png"}]
    d["buffers"][0]["byteLength"]=len(b)
    return d,b

class FinalGLBTests(unittest.TestCase):
    def test_textured_tangent_glb(self):
        d,b=fixture()
        qa,parts=inspect_review_glb(glb(d,b),1)
        self.assertEqual(qa["triangles"],1)
        self.assertEqual(set(parts["parts"]),{("Body","paint")})
    def test_reject_corrupted_final_glb(self):
        for case in ("image_uri","texture_index","buffer_range","tangent","budget","uv"):
            d,b=fixture();budget=1
            if case=="image_uri":d["images"][0]["uri"]="outside.png"
            if case=="texture_index":d["materials"][0]["normalTexture"]["index"]=10
            if case=="buffer_range":d["bufferViews"][0]["byteLength"]=len(b)+1
            if case=="tangent":
                a=d["accessors"][2];v=d["bufferViews"][a["bufferView"]]
                struct.pack_into("<4f",b,v["byteOffset"],0,0,1,1)
            if case=="budget":budget=0
            if case=="uv":d["materials"][0]["normalTexture"]["texCoord"]=1
            with self.subTest(case=case),self.assertRaises(ValueError):
                inspect_review_glb(glb(d,b),budget)
