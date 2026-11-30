import importlib.util
from pathlib import Path
import copy
import json
import unittest
ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location("next_gen_performance_audit",ROOT/"next_gen/performance_audit.py")
audit=importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)

class PerformanceAuditTests(unittest.TestCase):
    def setUp(self):
        self.data=json.loads((ROOT/"evidence/next-gen-editor-import/benchmark-40-cars.json").read_text())

    def test_historical_fixture(self):
        result=audit.analyze(self.data)
        self.assertTrue(result["all_families_reduce_primitives"])
        self.assertFalse(result["all_families_improve_p50"])
        self.assertFalse(result["all_families_improve_p95"])
        self.assertEqual(result["promotion"],"BLOCKED")
        self.assertEqual(result["families"]["monoposto-moderno"]["draw_calls"]["explicit"],6816)

    def test_invalid_measurements(self):
        for value in (0,-1,True,float("nan"),float("inf"),"4.3"):
            data=copy.deepcopy(self.data)
            data["gt"]["explicit"]["p50_ms"]=value
            with self.assertRaises(ValueError):audit.analyze(data)

    def test_missing_modes_and_percentiles(self):
        data=copy.deepcopy(self.data)
        del data["gt"]["explicit"]
        with self.assertRaises(ValueError):audit.analyze(data)
        data=copy.deepcopy(self.data)
        data["gt"]["explicit"]["p95_ms"]=.1
        with self.assertRaises(ValueError):audit.analyze(data)
