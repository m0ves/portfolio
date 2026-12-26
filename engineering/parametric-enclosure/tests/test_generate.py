"""Configuration rejection and real non-catalog generation tests."""
import copy,json,tempfile,sys,subprocess
from pathlib import Path
import unittest
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from generate import validate,build,validate_geometry,ConfigError
from unittest.mock import patch
import generate as module

def read(name="compact"):
    return json.loads((ROOT/"examples"/(name+".json")).read_text())

class Contract(unittest.TestCase):
    def assert_reject(self,change):
        c=read();change(c)
        with self.assertRaises(ConfigError):validate(c)
    def test_examples(self):
        for k in ("compact","wide","service"):
            self.assertGreater(validate(read(k))["W"],0)
    def test_extra_field(self):self.assert_reject(lambda c:c.update({"extra":True}))
    def test_missing_field(self):self.assert_reject(lambda c:c.pop("height"))
    def test_bool_width(self):self.assert_reject(lambda c:c.update(width=True))
    def test_negative(self):self.assert_reject(lambda c:c.update(width=-6))
    def test_nan(self):self.assert_reject(lambda c:c.update(depth=float("nan")))
    def test_low_cavity(self):self.assert_reject(lambda c:c.update(height=48,base=6,lid=5))
    def test_zero_clearance(self):self.assert_reject(lambda c:c.update(clearance=0))
    def test_too_wide_tray(self):self.assert_reject(lambda c:c["tray"].update(pitch_x=125))
    def test_too_high_tray(self):self.assert_reject(lambda c:c.update(height=48,base=5.5,lid=5))
    def test_unknown_port(self):self.assert_reject(lambda c:c["front"][0].update(kind="hexagon"))
    def test_port_overlap(self):self.assert_reject(lambda c:c["front"].append(copy.deepcopy(c["front"][0])))
    def test_port_edge(self):self.assert_reject(lambda c:c["front"][0].update(x=-72))
    def test_port_boss(self):self.assert_reject(lambda c:c["front"][1].update(x=64,z=43))
    def test_port_radius(self):self.assert_reject(lambda c:c["front"][0].update(radius=21))
    def test_crossed_vent(self):self.assert_reject(lambda c:c["vent"].update(pitch=5))
    def test_zero_bank(self):self.assert_reject(lambda c:c["vent"].update(banks=0))
    def test_vent_edge(self):self.assert_reject(lambda c:c["vent"].update(slots=21))
    def test_vent_boss(self):self.assert_reject(lambda c:c["vent"].update(slots=16,pitch=8,length=44))
    def test_non_catalog(self):
        # Actual new dimensions, vent-free lid and blank panel. Not a preset.
        c=read("service")
        c.update(name="New parameter test",width=197,depth=166,height=87,base=3.9,wall=3.4,panel=2.8,lid=2.7,clearance=.22)
        c["tray"].update(pitch_x=125,pitch_y=93,standoff=9,thickness=2.4)
        c["vent"].update(banks=0,slots=0)
        c["front"]=[]
        c["rear"]=[{"kind":"circle","x":0,"z":45,"diameter":22}]
        v,parts=build(c)
        q=validate_geometry(v,parts)
        self.assertTrue(q["passed"])
        self.assertEqual(len(parts),29)
        self.assertFalse(any("vent" in p["name"] for p in q["probes"]))
        self.assertEqual(round(q["dimensions"][0]["actual_mm"],6),197)
    def test_cli_rejects_bad_json(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"bad.json";p.write_text("{bad")
            result=subprocess.run([sys.executable,str(ROOT/"generate.py"),str(p),"--out",str(Path(d)/"out")],capture_output=True)
            self.assertEqual(result.returncode,2)
            self.assertFalse((Path(d)/"out").exists())
    def test_refuses_overwrite(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"keep.txt";p.write_text("unchanged")
            result=subprocess.run([sys.executable,str(ROOT/"generate.py"),str(ROOT/"examples"/"compact.json"),"--out",d],capture_output=True)
            self.assertEqual(result.returncode,4)
            self.assertEqual(p.read_text(),"unchanged")
    def test_huge_integer_rejected_cleanly(self): self.assert_reject(lambda c:c.update(width=10**400))
    def test_existing_file_and_symlink_are_not_output_dirs(self):
        with tempfile.TemporaryDirectory() as d:
            base=Path(d); keep=base/"keep.txt";keep.write_text("unchanged")
            empty=base/"empty";empty.mkdir();link=base/"link";outs=[keep]
            try:
                link.symlink_to(empty,target_is_directory=True)
            except OSError:
                # Windows without Developer Mode may deny symlink creation.
                pass
            else:
                outs.append(link)
            for out in outs:
                run=subprocess.run([sys.executable,str(ROOT/"generate.py"),str(ROOT/"examples"/"compact.json"),"--out",str(out)],capture_output=True,text=True)
                self.assertEqual(run.returncode,4,run.stderr)
                self.assertNotIn("Traceback",run.stderr)
            self.assertEqual(keep.read_text(),"unchanged");self.assertFalse(any(empty.iterdir()))
    def test_step_reimport_failure_does_not_publish_partial_package(self):
        with tempfile.TemporaryDirectory() as d:
            base=Path(d);out=base/"out";out.mkdir()
            with patch.object(sys,"argv",[str(ROOT/"generate.py"),str(ROOT/"examples"/"compact.json"),"--out",str(out)]), patch.object(module,"reimport_step",return_value={"passed":False}):
                self.assertEqual(module.main(),5)
            self.assertFalse(any(out.iterdir()))
            self.assertEqual(list(base.iterdir()),[out])
    def test_minimum_body_new_geometry(self):
        c=read("compact");c.update(width=130,depth=100,height=48,base=3,wall=3,lid=2.4,panel=2.4,clearance=.15,front=[],rear=[])
        c["vent"].update(banks=0,slots=0);c["tray"].update(pitch_x=50,pitch_y=35,thickness=1.8,standoff=5)
        v,parts=build(c);self.assertTrue(validate_geometry(v,parts)["passed"])
if __name__=="__main__":unittest.main(verbosity=2)
