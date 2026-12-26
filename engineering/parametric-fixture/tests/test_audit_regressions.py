"""Independent delivery, transaction and JS/Python domain tests.

Fast geometry stress is separate: verification/stress_audit.py.
"""
import json, random, shutil, subprocess, sys, tempfile, unittest, zipfile
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import generate as cad
from unique_parts import export_unique
BASE=json.loads((ROOT/"examples/studio.json").read_text())
FIELDS=("base_width_mm","base_depth_mm","base_thickness_mm","work_width_mm","work_depth_mm","work_height_mm","reach_mm")
def accepted(d):
    try:cad.parse(d);return True
    except (ValueError,TypeError):return False

class Audit(unittest.TestCase):
    def test_domain_parity(self):
        if not shutil.which("node"):self.skipTest("Node required for browser/Python parity")
        rng=random.Random(82733);cases=[None,[],{},BASE,dict(BASE,name="broken\n"),
            dict(BASE,name="path/escape"),dict(BASE,base_width_mm=True),dict(BASE,base_width_mm=10**400)]
        for _ in range(600):
            w=rng.uniform(100,360);d=rng.uniform(70,230);reach=rng.uniform(25,34)
            # Sample close to both anchor restrictions and to both dimensional limits.
            cfg=dict(BASE,work_width_mm=w,work_depth_mm=d,reach_mm=reach,
                base_width_mm=max(250,w+2*(19+reach+13+.5))+rng.choice([-1.,-.0001,0.,.0001,1.,20.]),
                base_depth_mm=max(190,d+2*(19+reach+13+.5))+rng.choice([-1.,-.0001,0.,.0001,1.,20.]),
                base_thickness_mm=rng.uniform(10,20),work_height_mm=rng.uniform(28,60))
            cases.append(cfg)
            cases.append(dict(cfg,**{rng.choice(FIELDS):rng.choice([-1,1e9,None,True,"abc"])}))
        for k in FIELDS:cases.append({n:v for n,v in BASE.items() if n!=k})
        cases.append(dict(BASE,unexpected=45))
        # A gigantic numeric JSON value becomes JS Infinity, invalid by the same range.
        script="import{validConfig}from "+json.dumps((ROOT/'config.mjs').as_uri())+";let s='';for await(const c of process.stdin)s+=c;console.log(JSON.stringify(JSON.parse(s).map(validConfig)));"
        x=subprocess.run(["node","--input-type=module","-e",script],input=json.dumps(cases),text=True,capture_output=True,check=True)
        py=[accepted(d) for d in cases];js=json.loads(x.stdout)
        self.assertEqual(len(js),len(py))
        self.assertEqual([i for i,(a,b) in enumerate(zip(py,js)) if a!=b],[])
        self.assertGreater(sum(py),100);self.assertGreater(sum(not x for x in py),100)
        print(f"ALIGN domain: {len(py)} cases, {sum(py)} accepted / {sum(not x for x in py)} rejected, parity")
    def test_failed_step_keeps_existing_empty_directory(self):
        cfg=cad.parse(BASE);parts=cad.build(cfg);v=cad.verify(cfg,parts)
        with tempfile.TemporaryDirectory() as td:
            out=Path(td)/"out";out.mkdir()
            with patch.object(cad.cq.importers,"importStep",side_effect=RuntimeError("deliberate STEP validation failure")):
                with self.assertRaises(RuntimeError):cad.export(cfg,parts,out,v,True)
            self.assertTrue(out.is_dir());self.assertEqual(list(out.iterdir()),[])
            self.assertEqual(list(Path(td).iterdir()),[out])
    def test_nonempty_and_file_destinations_not_modified(self):
        with tempfile.TemporaryDirectory() as td:
            x=Path(td)/"data";x.mkdir();marker=x/"assembly.glb";marker.write_bytes(b"untouched")
            for target in [x,marker]:
                res=subprocess.run([sys.executable,str(ROOT/'generate.py'),str(ROOT/'examples/studio.json'),"--out",str(target),"--skip-stl"],capture_output=True,text=True)
                self.assertNotEqual(res.returncode,0);self.assertEqual(marker.read_bytes(),b"untouched")
            self.assertEqual(list(x.iterdir()),[marker])
    def test_unique_zip_atomic_no_clobber(self):
        with tempfile.TemporaryDirectory() as td:
            out=Path(td)/"new.zip"
            export_unique(ROOT/"examples/compact.json",out)
            before=out.read_bytes()
            with zipfile.ZipFile(out) as z:
                self.assertIsNone(z.testzip());self.assertEqual(len(z.namelist()),12)
            with self.assertRaises(ValueError):export_unique(ROOT/"examples/studio.json",out)
            self.assertEqual(before,out.read_bytes())
    def test_boolean_and_numeric_exception_contract(self):
        for v in [10**400,True,float("nan"),float("inf")]:
            with self.assertRaises(cad.ConfigError):cad.parse(dict(BASE,base_width_mm=v))
    def test_new_simultaneous_gate(self):
        g=cad.parse(BASE);p=cad.build(g)
        report=cad.verify(g,p)
        self.assertTrue(report["all_pass"])
        self.assertEqual([r["open_mm"] for r in report["simultaneous_release_samples"]],[0,4,8])
        self.assertTrue(all(r["passed"] for r in report["simultaneous_release_samples"]))
if __name__=="__main__":unittest.main(verbosity=2)
