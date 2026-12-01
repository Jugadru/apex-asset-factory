import sys
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from asset_factory.uv_guard import topology,validate
from asset_factory.uv_guard_flip import repair,faces_from_indices
from asset_factory.uv_guard_vehicle_probe import hybrid

class UVGuardFlipTests(unittest.TestCase):
    def setUp(self):
        self.p=[(0.,0.,0.),(1.,0.,0.),(1.,1.,0.),(0.,1.,0.)]
        # UV points a,b,c collinear on the boundary of a triangle chart;
        # alternative diagonal partitions the positive-area chart.
        self.uv=[(0.,0.),(.5,.5),(1.,1.),(0.,1.)]
        self.ids=[0,1,2,0,2,3]

    def test_flip_keeps_count_rows_and_boundary(self):
        r=repair(self.p,self.uv,self.ids)
        self.assertEqual(r["status"],"PASS")
        self.assertEqual(r["initial_bad"],1)
        self.assertEqual(r["flips"],1)
        self.assertEqual(r["remaining_bad"],0)
        self.assertEqual(set(r["indices"]),set(self.ids))
        self.assertEqual(len(r["indices"]),len(self.ids))
        self.assertEqual(topology(faces_from_indices(self.ids))[1:],topology(faces_from_indices(r["indices"]))[1:])
        validate(self.p,self.uv,faces_from_indices(r["indices"]))
        self.assertEqual(r,repair(self.p,self.uv,self.ids))

    def test_uv2_rejects_degenerate_new_diagonal(self):
        uv2=[(0.,0.),(1.,0.),(1.,1.),(.5,0.)]
        r=repair(self.p,self.uv,self.ids,uv2=uv2)
        self.assertEqual(r["status"],"BLOCKED")

    def test_geometric_degeneracy_not_hidden(self):
        with self.assertRaises(ValueError):
            repair(self.p,self.uv,[0,0,2,0,2,3])

    def test_hybrid_fallback_and_accounting(self):
        row={"key":"0:0","positions":self.p,"uv":self.uv,"uv2":[],
             "targets":[{"level":0,"target":2,"stock_bad":1,"stock_indices":self.ids},
                        {"level":1,"target":1,"stock_bad":1,"stock_indices":[0,1,2]}]}
        plans,out=hybrid([row],{"0:0":[]})
        self.assertEqual([x["method"] for x in out],["diagonal_flip","blocked"])
        self.assertEqual(len(plans["0:0"]),1)
