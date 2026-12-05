"""Dependency isolation, not a new native homologation."""
import ast
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from asset_factory import authored_mesh_contract as stable
from asset_factory import explicit_lod, serialized_tangents, visual_isolation


class AuthoredMeshContractTest(unittest.TestCase):
    def test_legacy_exports_are_same_functions(self):
        for module, names in (
            (explicit_lod, ("number", "validate_policy", "select_level")),
            (serialized_tangents, ("geometry", "rows", "sha", "unpack")),
            (visual_isolation, ("sha", "unpack")),
        ):
            for name in names:
                self.assertIs(getattr(module, name), getattr(stable, name), name)

    def test_next_gen_import_does_not_load_experiments(self):
        code = """import runpy,sys
from pathlib import Path
# Match direct script execution: the entrypoint's directory is importable.
# -I still excludes ambient PYTHONPATH and user site packages.
entry = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(entry.parent))
namespace = runpy.run_path(str(entry), run_name='dependency_probe')
import fleet
assert Path(fleet.__file__).resolve() == entry.with_name('fleet.py')
assert namespace['VEHICLES'] is fleet.VEHICLES
assert len(fleet.VEHICLES) == 4
banned = ('explicit_lod', 'serialized_tangents', 'visual_isolation',
          'atlas_capture', 'stage_pbr', 'uv_atlas', 'paired_atlas_export',
          'tangent_recovery', 'native_atlas_qa', 'explicit_gt_native')
loaded = sorted(k for k in sys.modules if k.startswith('asset_factory.'))
assert not any('asset_factory.' + name in loaded for name in banned), loaded
assert 'asset_factory.authored_mesh_contract' in loaded
"""
        result = subprocess.run([sys.executable, "-I", "-c",
                        "import sys; sys.path.insert(0, sys.argv.pop(1)); " + code,
                        str(ROOT/"tools"), str(ROOT/"next_gen/integrate.py")],
                       cwd=ROOT, check=False, capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_stable_module_has_only_read_only_validation_dependencies(self):
        tree = ast.parse((ROOT/"tools/asset_factory/authored_mesh_contract.py").read_text())
        deps = {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
        self.assertEqual(deps, {"asset_factory.validate_glb"})
        self.assertEqual(stable.select_level(20, 0, [18, 30, 45], 2), 1)
        with self.assertRaises(ValueError):
            stable.validate_policy([18,19,45],2)


if __name__ == "__main__":
    unittest.main()
