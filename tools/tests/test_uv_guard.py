"""UV Guard regression: synthetic unit tests, not approval of real assets."""
import sys
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from asset_factory.uv_guard import simplify,validate,topology
from asset_factory.uv_guard_vehicle_probe import evaluate

def grid(n=10):
    p=[(float(x),float(y),0.) for y in range(n+1) for x in range(n+1)]
    uv=[(x/n,y/n) for x,y,_ in p]
    f=[]
    for y in range(n):
        for x in range(n):
            a=y*(n+1)+x;b=a+1;c=a+n+1;d=c+1
            f.extend([(a,b,d),(a,d,c)])
    return p,uv,f

class UVGuardTest(unittest.TestCase):
    def test_exact_reduction_and_boundary(self):
        p,uv,f=grid()
        result=simplify(p,uv,f,100,uv2=uv)
        self.assertEqual(result["status"],"PASS")
        self.assertEqual(result["triangles"],100)
        ids=result["indices"]; new=[tuple(ids[i:i+3]) for i in range(0,len(ids),3)]
        validate(p,uv,new)
        self.assertEqual(topology(f)[1:],topology(new)[1:])
        self.assertEqual(result,simplify(p,uv,f,100,uv2=uv))

    def test_odd_target_fails_closed(self):
        p,uv,f=grid()
        self.assertEqual(simplify(p,uv,f,101)["status"],"BLOCKED")

    def test_budget_fails_closed(self):
        p,uv,f=grid()
        self.assertEqual(simplify(p,uv,f,100,max_collapses=1)["status"],"BLOCKED")

    def test_invalid_input_rejected(self):
        with self.assertRaises(ValueError):
            simplify([(0,0,0),(1,0,0),(0,1,0)],[(0,0)]*3,[(0,1,2)],1)

    def test_all_targets_accounted_for(self):
        p,uv,f=grid(4)
        plans,rows,reasons=evaluate([{"key":"0:0","positions":p,"uv":uv,"uv2":[],
            "indices":[v for t in f for v in t],"targets":[{"level":0,"target":24,"stock_bad":3},{"level":1,"target":23,"stock_bad":0}]}])
        self.assertEqual(len(rows),2)
        self.assertEqual(len(plans["0:0"]),1)
        self.assertEqual(sum(reasons.values()),1)

    def test_directed_preserves_protected_boundary(self):
        p=[(0.,0.,0.),(1.,0.,0.),(1.,1.,0.),(0.,1.,0.),(.5,.5,0.)]
        uv=[(x,y) for x,y,_ in p]
        f=[(0,1,4),(1,2,4),(2,3,4),(3,0,4)]
        self.assertEqual(simplify(p,uv,f,2)["status"],"BLOCKED")
        result=simplify(p,uv,f,2,uv2=uv,allow_locked_destination=True)
        self.assertEqual(result["status"],"PASS")
        self.assertEqual(result["locked_destination_collapses"],1)
        ids=result["indices"]
        new=[tuple(ids[i:i+3]) for i in range(0,len(ids),3)]
        self.assertEqual(set(ids),{0,1,2,3})
        self.assertEqual(topology(f)[1:],topology(new)[1:])
        validate(p,uv,new)
        self.assertEqual(result,simplify(p,uv,f,2,uv2=uv,allow_locked_destination=True))

    def test_directed_never_removes_duplicate_position_row(self):
        p=[(0.,0.,0.),(1.,0.,0.),(1.,1.,0.),(0.,1.,0.),(.5,.5,0.),(.5,.5,0.)]
        uv=[(x,y) for x,y,_ in p]
        f=[(0,1,4),(1,2,4),(2,3,4),(3,0,4)]
        self.assertEqual(simplify(p,uv,f,2,allow_locked_destination=True)["status"],"BLOCKED")
