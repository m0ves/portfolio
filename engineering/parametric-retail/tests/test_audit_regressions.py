"""Independent transaction, generated scene, JS/Python domain checks."""
import json, random, shutil, subprocess, sys, tempfile, unittest, zipfile
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import generate as cad
BASE=json.loads((ROOT/"configs/compact.json").read_text())
def accepted(d):
    try:cad.parse(d);return True
    except (ValueError,TypeError):return False
class Audit(unittest.TestCase):
    def test_domain_parity(self):
        if not shutil.which("node"):self.skipTest("Node required for browser/Python parity")
        rng=random.Random(90137)
        cases=[None,[],{},BASE,dict(BASE,name="broken\n"),dict(BASE,name="../path"),dict(BASE,height_mm=True),
          dict(BASE,height_mm=10**400),dict(BASE,shelf_slots=[0.0,4.0,8.0]),dict(BASE,shelf_slots=[0.,3.2]),dict(BASE,shelf_slots=[True,4])]
        for _ in range(600):
            pitch=rng.uniform(64,96);height=rng.uniform(1000,1900);limit=int((height-390)/pitch)
            slots=sorted(rng.sample(range(limit+1),rng.randint(2,min(limit+1,5))))
            cfg=dict(BASE,frame_width_mm=rng.uniform(620,1240),frame_depth_mm=rng.uniform(380,520),height_mm=height,pitch_mm=pitch,shelf_slots=slots,finish=rng.choice(["pearl","graphite","moss"]))
            cases.append(cfg)
            cases.append(dict(cfg,**{rng.choice(["frame_width_mm","frame_depth_mm","pitch_mm","height_mm","shelf_slots","finish"]):rng.choice([None,True,"abc",-1,1e9])}))
        for k in BASE:cases.append({n:v for n,v in BASE.items() if n!=k})
        cases.append(dict(BASE,unexpected=45))
        script="import{validateConfig}from "+json.dumps((ROOT/'config.mjs').as_uri())+";let s='';for await(const c of process.stdin)s+=c;console.log(JSON.stringify(JSON.parse(s).map(x=>validateConfig(x)===null)));"
        x=subprocess.run(["node","--input-type=module","-e",script],input=json.dumps(cases),text=True,capture_output=True,check=True)
        py=[accepted(d) for d in cases];js=json.loads(x.stdout)
        self.assertEqual(len(js),len(py));self.assertEqual([i for i,(a,b) in enumerate(zip(py,js)) if a!=b],[])
        self.assertGreater(sum(py),100);self.assertGreater(sum(not x for x in py),100)
        print(f"TESSERA domain: {len(py)} cases, {sum(py)} accepted / {sum(not x for x in py)} rejected, parity")
    def test_no_mixed_output_with_skip_mesh(self):
        with tempfile.TemporaryDirectory() as td:
            out=Path(td)/"out";out.mkdir();mesh=out/"assembly.glb";mesh.write_bytes(b"stale-mesh");z=out/"parts.zip";z.write_bytes(b"stale-zip")
            run=subprocess.run([sys.executable,str(ROOT/'generate.py'),str(ROOT/'configs/compact.json'),"--out",str(out),"--skip-mesh"],capture_output=True,text=True)
            self.assertNotEqual(run.returncode,0);self.assertEqual(mesh.read_bytes(),b"stale-mesh");self.assertEqual(z.read_bytes(),b"stale-zip")
            self.assertEqual(set(out.iterdir()),{mesh,z})
    def test_failed_step_keeps_existing_empty_directory(self):
        cfg=dict(BASE,shelf_slots=[0,3]);g=cad.parse(cfg);parts,joints=cad.build(g)
        with tempfile.TemporaryDirectory() as td:
            out=Path(td)/"out";out.mkdir()
            with patch.object(cad.cq.importers,"importStep",side_effect=RuntimeError("deliberate STEP validation failure")):
                with self.assertRaises(RuntimeError):cad.export_assembly(g,parts,joints,out,cfg,True)
            self.assertTrue(out.is_dir());self.assertEqual(list(out.iterdir()),[]);self.assertEqual(list(Path(td).iterdir()),[out])
    def test_custom_complete_scene_and_manifest(self):
        cfg=dict(BASE,name="audit_new",frame_width_mm=621.2,frame_depth_mm=382.4,height_mm=1010.5,pitch_mm=90,shelf_slots=[0,3],finish="moss")
        g=cad.parse(cfg);parts,joints=cad.build(g)
        with tempfile.TemporaryDirectory() as td:
            out=Path(td)/"new";r=cad.export_assembly(g,parts,joints,out,cfg)
            self.assertTrue(r["pass_"]);self.assertEqual(g.footprint,tuple(r["measured_envelope_mm"]));self.assertEqual(len(parts),82)
            self.assertEqual({p.name for p in out.iterdir()},{"assembly.step","assembly.glb","scene.json","config.json","bom.csv","parts.zip","verification.json"})
            scene=json.loads((out/"scene.json").read_text());self.assertEqual(scene["bbox_mm"],list(r["envelope_bbox_mm"]));self.assertEqual(len(scene["parts"]),82)
            expected={p["name"]:p for p in r["part_manifest"]}
            for p in scene["parts"]:
                self.assertEqual(p["bbox_mm"],list(expected[p["name"]]["bbox_mm"]))
                self.assertEqual(p["explode"],list(expected[p["name"]]["explode_mm"]))
            with zipfile.ZipFile(out/"parts.zip") as z:
                self.assertIsNone(z.testzip());self.assertEqual(z.read("bom.csv"),(out/"bom.csv").read_bytes());self.assertEqual(z.read("config.json"),(out/"config.json").read_bytes())
    def test_integral_values_and_large_numbers(self):
        self.assertEqual(cad.parse(dict(BASE,shelf_slots=[0.0,4.0,8.0])).slots,(0,4,8))
        for v in [10**400,True,float("nan"),float("inf")]:
            with self.assertRaises(ValueError):cad.parse(dict(BASE,height_mm=v))
if __name__=="__main__":unittest.main(verbosity=2)
