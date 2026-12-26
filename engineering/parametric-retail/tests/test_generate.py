import json,sys,tempfile,unittest,copy
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from generate import parse,build,audit,export_assembly

class T(unittest.TestCase):
 def setUp(self):self.data=json.loads((ROOT/"configs/atelier.json").read_text())
 def invalid(self,key,val):
  data=copy.deepcopy(self.data);data[key]=val
  with self.assertRaises(ValueError):parse(data)
 def test_01_unknown(self):self.invalid("unknown",1)
 def test_02_width(self):self.invalid("frame_width_mm",9000)
 def test_03_depth(self):self.invalid("frame_depth_mm",200)
 def test_04_height(self):self.invalid("height_mm",600)
 def test_05_pitch(self):self.invalid("pitch_mm",5)
 def test_06_sorted(self):self.invalid("shelf_slots",[4,0])
 def test_07_unique(self):self.invalid("shelf_slots",[0,0])
 def test_08_slot_type(self):self.invalid("shelf_slots",[0,True])
 def test_09_spacing(self):self.invalid("shelf_slots",[0,1])
 def test_10_slot_end(self):self.invalid("shelf_slots",[0,100])
 def test_11_slot_start(self):self.invalid("shelf_slots",[-1,4])
 def test_12_nan(self):self.invalid("height_mm",float("nan"))
 def test_13_finish(self):self.invalid("finish","invalid")
 def test_14_path(self):self.invalid("name","../../tmp")
 def test_15_boolean_dimension(self):self.invalid("frame_width_mm",True)
 @unittest.skipUnless((ROOT/'examples/atelier/verification.json').exists(),'Published CAD catalog required')
 def test_16_catalog_configs(self):
  for f in (ROOT/"configs").glob("*.json"):
   with self.subTest(case=f.name):
    g=parse(json.loads(f.read_text()));r=json.loads((ROOT/"examples"/g.name/"verification.json").read_text());self.assertEqual(tuple(r["measured_envelope_mm"]),g.footprint);self.assertEqual(len(r["deck_gaps"]),len(g.slots));self.assertTrue(r["pass_"])
 def test_17_slot_mapping(self):
  g=parse(self.data);self.assertEqual(g.zcentres,(250,570,890,1210));self.assertEqual(len(g.holes),14)
 def test_18_noncatalog_real_geometry(self):
  val=dict(name="acceptance",frame_width_mm=777,frame_depth_mm=413,height_mm=1298,pitch_mm=72,shelf_slots=[1,5,10],finish="pearl")
  g=parse(val);parts,joints=build(g)
  self.assertEqual(len(parts),101)
  with tempfile.TemporaryDirectory() as d:
   r=export_assembly(g,parts,joints,Path(d),val,True)
   self.assertTrue(r["pass_"]);self.assertEqual(tuple(r["measured_envelope_mm"]),g.footprint)
   self.assertEqual([x["deck_height_mm"] for x in r["deck_gaps"]],[362,650,1010])
   self.assertEqual(len(r["overlaps"]),0);self.assertEqual(r["joint_count"],36)
 @unittest.skipUnless((ROOT/'examples/atelier/verification.json').exists(),'Published CAD catalog required')
 def test_19_bom_and_parts(self):
  import csv,zipfile
  for f in (ROOT/"examples").glob("*/bom.csv"):
   rows=list(csv.DictReader(f.read_text().splitlines()));r=json.loads(f.with_name("verification.json").read_text())
   self.assertEqual(sum(int(x["quantity"]) for x in rows),r["solid_count"])
   with zipfile.ZipFile(f.with_name("parts.zip")) as z:self.assertEqual(len([s for s in z.namelist() if s.endswith(".stl")]),len(rows))
if __name__=="__main__":unittest.main(verbosity=2)
