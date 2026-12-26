import copy
import json
from pathlib import Path
import tempfile
import unittest
import sys
import subprocess
import hashlib
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import generate as h

ROOT=Path(__file__).resolve().parents[1]
def fixture(): return json.loads((ROOT/"examples/bench44.json").read_text())

class Validation(unittest.TestCase):
    def expect(self,fn):
        a=fixture(); fn(a)
        with self.assertRaises(h.ConfigError):
            h.parse(a)
    def test_examples(self):
        for path in (ROOT/"examples").glob("*.json"):
            self.assertGreater(len(h.parse(json.loads(path.read_text())).modules),1)
    def test_bad_grid_shape(self): self.expect(lambda d:d.update(grid=[4]))
    def test_bool_pitch(self): self.expect(lambda d:d.update(pitch_mm=True))
    def test_nan_pitch(self): self.expect(lambda d:d.update(pitch_mm=float("nan")))
    def test_bad_fit(self): self.expect(lambda d:d.update(socket_fit_per_side_mm=.01))
    def test_depth_vs_foot(self): self.expect(lambda d:d.update(foot_height_mm=3))
    def test_pocket_floor(self): self.expect(lambda d:d.update(socket_depth_mm=4))
    def test_extra_field(self): self.expect(lambda d:d.update(pith_mm=42))
    def test_duplicate(self): self.expect(lambda d:d["modules"][1].update(name="long_tools"))
    def test_reserved(self): self.expect(lambda d:d["modules"][1].update(name="base"))
    def test_generated_id_collision(self): self.expect(lambda d:d["modules"][1].update(name="long_tools_divider_01"))
    def test_path_traversal(self): self.expect(lambda d:d["modules"][1].update(name="../bad"))
    def test_oob(self): self.expect(lambda d:d["modules"][0].update(cell=[3,0]))
    def test_shared_cells(self): self.expect(lambda d:d["modules"][1].update(cell=[1,0]))
    def test_fraction_duplicate(self): self.expect(lambda d:d["modules"][0].update(dividers=[.4,.4]))
    def test_fraction_corners(self): self.expect(lambda d:d["modules"][0].update(dividers=[.02]))
    def test_too_short(self): self.expect(lambda d:d["modules"][0].update(height_mm=11))
    def test_scoop_boolean(self): self.expect(lambda d:d["modules"][0].update(front_scoop=1))
    def test_color_choice(self): self.expect(lambda d:d["modules"][0].update(color="purple"))
    def test_color_type(self): self.expect(lambda d:d["modules"][0].update(color=["ochre"]))

    def test_huge_integer(self): self.expect(lambda d:d.update(pitch_mm=10**400))

class RealCAD(unittest.TestCase):
    def test_changed_new_layout_build_roundtrip(self):
        d={"name":"fourth_case","grid":[2,2],"pitch_mm":51.5,"border_mm":10,
           "mount_holes":False,"socket_fit_per_side_mm":.42,
           "modules":[{"name":"wide","cell":[0,0],"span":[2,1],"height_mm":33.3,"dividers":[.37]},
                      {"name":"single","cell":[0,1],"span":[1,1],"height_mm":22}]}
        g=h.parse(d)
        parts=h.build(g)
        self.assertEqual(len(parts),4)
        checks=h.verify(g,parts)
        self.assertTrue(checks["pass"],checks)
        with tempfile.TemporaryDirectory() as td:
            out=Path(td); src=out/"input.json";src.write_text(json.dumps(d))
            h.export(g,parts,src,out,True,True)
            checks=h.reimport(out/"assembly.step",parts)
            self.assertTrue(checks["pass"],checks)
    def test_cli_fresh_output_and_protect_repeat(self):
        with tempfile.TemporaryDirectory() as td:
            out=Path(td)/"output"
            cmd=[sys.executable,str(ROOT/"generate.py"),str(ROOT/"examples/bench44.json"),"--out",str(out),"--skip-stl"]
            run=subprocess.run(cmd,capture_output=True,text=True)
            self.assertEqual(run.returncode,0,run.stderr)
            # New CLI output uses explicit non-metallic PBR and metric-scale GLB.
            from struct import unpack_from
            payload=(out/"assembly.glb").read_bytes()
            n=unpack_from("<I",payload,12)[0]
            gltf=json.loads(payload[20:20+n])
            self.assertTrue(all(m["pbrMetallicRoughness"]["metallicFactor"]==0 for m in gltf["materials"]))
            self.assertTrue(json.loads((out/"verification.json").read_text())["all_pass"])
            snapshot=hashlib.sha256((out/"assembly.step").read_bytes()).digest()
            repeat=subprocess.run(cmd,capture_output=True,text=True)
            self.assertNotEqual(repeat.returncode,0)
            self.assertIn("new or empty directory",repeat.stderr)
            self.assertEqual(hashlib.sha256((out/"assembly.step").read_bytes()).digest(),snapshot)
    def test_overlap_detector_rejects_bad_placement(self):
        first=h.box(0,0,0,10,10,10)
        second=h.box(2,0,0,10,10,10)
        report=h.pairs([("a",first),("b",second)])
        self.assertFalse(report["pass"])
        self.assertAlmostEqual(report["max_overlap_mm3"],800,6)
    def test_contact_not_interference(self):
        first=h.box(0,0,0,10,10,10)
        second=h.box(10,0,0,10,10,10)
        self.assertTrue(h.pairs([("a",first),("b",second)])["pass"])

    def test_export_failure_does_not_publish_partial_package(self):
        with tempfile.TemporaryDirectory() as td:
            base=Path(td);out=base/"output";out.mkdir()
            with patch.object(sys,"argv",[str(ROOT/"generate.py"),str(ROOT/"examples"/"bench44.json"),"--out",str(out),"--skip-stl","--skip-glb"]), patch.object(h,"reimport",return_value={"pass":False}):
                self.assertNotEqual(h.main(),0)
            self.assertFalse(any(out.iterdir()));self.assertEqual(list(base.iterdir()),[out])
    def test_minimum_layout_real_geometry(self):
        d={"name":"min_case","grid":[2,2],"pitch_mm":34,"border_mm":8,"base_floor_mm":4.4,"rim_height_mm":4,"wall_mm":3.8,"bin_floor_mm":5.5,"module_gap_mm":2.4,"socket_fit_per_side_mm":.2,"foot_height_mm":1.5,"socket_depth_mm":1.8,"divider_thickness_mm":3.2,"divider_fit_per_side_mm":.18,"mount_holes":True,"modules":[{"name":"one","cell":[0,0],"span":[1,1],"height_mm":19},{"name":"two","cell":[1,0],"span":[1,2],"height_mm":19}]}
        g=h.parse(d);parts=h.build(g)
        self.assertTrue(h.verify(g,parts)["pass"])
if __name__=="__main__": unittest.main(verbosity=2)
