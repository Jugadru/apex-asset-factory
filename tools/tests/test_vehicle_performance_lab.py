import copy
import importlib.util
import sys
from pathlib import Path
import unittest
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"next_gen"))
try:
    spec=importlib.util.spec_from_file_location("vehicle_lab",ROOT/"next_gen/vehicle_performance_lab.py")
    lab=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(lab)
finally:
    sys.path.pop(0)

class VehicleLabTests(unittest.TestCase):
    def report(self):
        return {"family":"gt","vehicles":10,"mode":"baseline","trial":1,"resolution":[1280,720],
            "warmup":60,"adapter":"test","godot":{"hex":1},"rollback":"PASS","promotion":"BLOCKED",
            "captures":[{"checkpoint":i,"levels":[10,0,0,0],"batched_parts":0,
                "capture":{"sha256":"a"*64,"width":1280,"height":720,"format":5,"primitives":20,"draw_calls":10}} for i in range(3)],
            "frame_ms":[2.0]*150,"sync_us":[0]*150,"draw_calls":[10]*150,"primitives":[20]*150,
            "reported_video_bytes":10,"reported_texture_bytes":5,"reported_buffer_bytes":5}

    def test_pair_rejects_drift(self):
        a=self.report()
        b=copy.deepcopy(a)
        b["mode"]="batch"
        self.assertFalse(lab.compare(a,b)["draw_calls_improved"])
        b["captures"][1]["capture"]["sha256"]="b"*64
        with self.assertRaises(ValueError):
            lab.compare(a,b)

    def test_report_rejects_incomplete_and_nonfinite(self):
        a=self.report()
        lab.check_report(a,"gt",10,"baseline",1)
        for bad in ([1]*149,[float("nan")]*150,[0]*150):
            b=copy.deepcopy(a)
            b["frame_ms"]=bad
            with self.assertRaises(ValueError):
                lab.check_report(b,"gt",10,"baseline",1)
