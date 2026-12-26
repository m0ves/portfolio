import copy,json,tempfile,unittest,sys,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import generate as h
def cfg():return json.loads((ROOT/'examples/studio.json').read_text())
class Inputs(unittest.TestCase):
 def invalid(self,key,val):
  d=cfg();d[key]=val
  with self.assertRaises(h.ConfigError):h.parse(d)
 def test_01_three_inputs(self):
  for p in (ROOT/'examples').glob('*.json'):self.assertGreater(h.parse(json.loads(p.read_text())).base_width_mm,249)
 def test_02_bool(self):self.invalid("base_width_mm",True)
 def test_03_nan(self):self.invalid("base_depth_mm",float("nan"))
 def test_04_inf(self):self.invalid("work_height_mm",float("inf"))
 def test_05_min(self):self.invalid("base_thickness_mm",9)
 def test_06_max(self):self.invalid("reach_mm",35)
 def test_07_name_escape(self):self.invalid("name","../name")
 def test_08_bad_name(self):self.invalid("name","BAD")
 def test_09_non_numeric(self):self.invalid("work_depth_mm","124")
 def test_10_unknown_field(self):self.invalid("new-field",1)
 def test_11_missing_field(self):
  d=cfg();d.pop("work_height_mm")
  with self.assertRaises(h.ConfigError):h.parse(d)
 def test_12_insufficient_X(self):self.invalid("work_width_mm",340)
 def test_13_insufficient_Y(self):self.invalid("work_depth_mm",230)
 def test_14_numeric_float_accepted(self):
  d=cfg();d["work_width_mm"]=171.3;self.assertEqual(h.parse(d).work_width_mm,171.3)
class Geometry(unittest.TestCase):
 def test_15_distinct_parameter_geometry(self):
  a=h.parse(cfg());d=cfg();d.update(name="fourth",base_width_mm=373.5,base_depth_mm=273.5,base_thickness_mm=13.7,work_width_mm=185.1,work_depth_mm=128.1,reach_mm=29.3)
  b=h.parse(d);s=h.base_shape(a);t=h.base_shape(b);self.assertNotAlmostEqual(s.Volume(),t.Volume());self.assertAlmostEqual(h.bb(t)[3]-h.bb(t)[0],373.5,6)
 def test_16_positive_overlap_rejected(self):
  p=h.Part("a","base","a",h.box(0,0,0,10,10,10));q=h.Part("b","base","b",h.box(2,0,0,10,10,10));r=h.pair_check([p,q])
  self.assertFalse(r["passed"]);self.assertAlmostEqual(r["max_overlap_mm3"],800,6)
 def test_17_contact_is_not_overlap(self):
  p=h.Part("a","base","a",h.box(0,0,0,10,10,10));q=h.Part("b","base","b",h.box(10,0,0,10,10,10));self.assertTrue(h.pair_check([p,q])["passed"])
 def test_18_real_cli_fourth_case_and_safe_repeat(self):
  data=cfg();data.update(name="fourth",base_width_mm=383.5,base_depth_mm=281.2,base_thickness_mm=15.3,work_width_mm=187.1,work_depth_mm=130.2,work_height_mm=40,reach_mm=29.7)
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/"input.json";p.write_text(json.dumps(data));out=Path(d)/"out"
   cmd=[sys.executable,str(ROOT/'generate.py'),str(p),'--out',str(out),'--skip-stl']
   r=subprocess.run(cmd,capture_output=True,text=True);self.assertEqual(r.returncode,0,r.stderr)
   report=json.loads((out/'verification.json').read_text());self.assertTrue(report['all_pass']);self.assertEqual(report['valid_solids'],42)
   m=json.loads((out/'manifest.json').read_text());self.assertAlmostEqual(m['parts'][0]['bbox_mm'][3]-m['parts'][0]['bbox_mm'][0],383.5,6)
   before=(out/'assembly.step').read_bytes();again=subprocess.run(cmd,capture_output=True,text=True)
   self.assertNotEqual(again.returncode,0);self.assertEqual(before,(out/'assembly.step').read_bytes())
 @unittest.skipUnless((ROOT/'examples/studio/manifest.json').exists(),'Published CAD catalog required')
 def test_19_exported_native_counts(self):
  for case in ("compact","studio","wide"):
   m=json.loads((ROOT/'examples'/case/'manifest.json').read_text());r=json.loads((ROOT/'examples'/case/'verification.json').read_text())
   self.assertEqual(len(m['parts']),42);self.assertTrue(r['all_pass']);self.assertEqual(r['pair_check']['pairs'],861);self.assertEqual(len(r['release_samples']),9)
 @unittest.skipUnless((ROOT/'examples/studio/manifest.json').exists(),'Published CAD catalog required')
 def test_20_exported_same_contact_planes(self):
  for case in ("compact","studio","wide"):
   r=json.loads((ROOT/'examples'/case/'verification.json').read_text());self.assertEqual(len(r['contact_planes']),6);self.assertTrue(all(c['passed'] for c in r['contact_planes']))
if __name__=="__main__":unittest.main(verbosity=2)
