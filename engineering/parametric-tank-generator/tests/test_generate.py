"""Audit regressions. Real OCCT geometry, controlled boundaries, no physical claims."""
import copy,json,sys,tempfile,subprocess,unittest
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import generate as g

def basic():
    return dict(length=515,width=300,height=320,corner_radius=20,wall=3.2,top=[])

class InputContract(unittest.TestCase):
    def rejects(self,change):
        c=basic();change(c)
        with self.assertRaises(ValueError): g.check_inputs(c)
    def test_radius_that_failed_occt_now_rejected(self):
        self.rejects(lambda c:c.update(corner_radius=7,wall=1))
    def test_curve_cap_previously_blocked(self):
        self.rejects(lambda c:c.update(length=420,width=200,height=150,corner_radius=61,wall=3,side_cap=True,trim_rings=True))
    def test_top_wrong_type(self):
        self.rejects(lambda c:c.update(top={}))
    def test_top_nonobject(self):
        self.rejects(lambda c:c.update(top=['port']))
    def test_top_missing_size(self):
        self.rejects(lambda c:c.update(top=[{'kind':'tower','u':.5,'y':0}]))
    def test_top_extra_key(self):
        self.rejects(lambda c:c.update(top=[{'kind':'port','u':.5,'y':0,'size':15,'typo':1}]))
    def test_unknown_root_field(self):
        self.rejects(lambda c:c.update(monut=True))
    def test_numeric_bool(self):
        self.rejects(lambda c:c.update(length=True))
    def test_numeric_nonfinite(self):
        self.rejects(lambda c:c.update(length=float('nan')))
    def test_numeric_huge_integer(self):
        self.rejects(lambda c:c.update(length=10**400))
    def test_top_huge_integer(self):
        self.rejects(lambda c:c.update(top=[{'kind':'port','u':.5,'y':10**400,'size':15}]))
    def test_top_unhashable_kind(self):
        self.rejects(lambda c:c.update(top=[{'kind':[],'u':.5,'y':0,'size':15}]))
    def test_valid_documented_examples(self):
        for name in ('tall','wide'):
            g.check_inputs(json.loads((ROOT/'examples'/f'{name}.json').read_text()))

class ActualCAD(unittest.TestCase):
    def test_new_radius_boundary(self):
        c=basic();c.update(length=420,width=200,height=150,corner_radius=11,wall=1)
        p=g.build(c);self.assertEqual(g.verify(p,c)['body_mm'],[420,200,150])
    def test_side_cap_real_bore(self):
        c=basic();c.update(side_cap=True,end_plug=True)
        p=g.build(c);q=g.verify(p,c)
        self.assertEqual(len(q['shell_opening_probes']),1)
        self.assertLessEqual(q['shell_opening_probes'][0]['residual_mm3'],.001)
        # Negative control: replace the opened shell by an otherwise identical
        # closed one. Geometry verifier must catch blocked bore, not just flags.
        closed=next(s for n,s,_ in g.build(dict(c,side_cap=False)) if n=='reservoir-shell')
        broken=[(n,closed if n=='reservoir-shell' else s,color) for n,s,color in p]
        with self.assertRaisesRegex(ValueError,'Перекрытые отверстия'):
            g.verify(broken,c)
    def test_no_overwrite_and_alias(self):
        with tempfile.TemporaryDirectory() as td:
            td=Path(td);c=td/'input.json';c.write_text(json.dumps(basic()))
            out=td/'output.step';out.write_bytes(b'keep')
            def cli(*args):
                return subprocess.run([sys.executable,str(ROOT/'generate.py'),str(c),*map(str,args)],capture_output=True,text=True)
            a=cli(out);self.assertEqual(a.returncode,2);self.assertEqual(out.read_bytes(),b'keep')
            a=cli(c);self.assertEqual(a.returncode,2);self.assertNotIn('Traceback',a.stderr)
            alias=td/'alias.step'
            a=cli(alias,'--mesh',alias);self.assertEqual(a.returncode,2);self.assertFalse(alias.exists())
    def test_failed_roundtrip_never_publishes_files(self):
        with tempfile.TemporaryDirectory() as td:
            td=Path(td);c=td/'input.json';c.write_text(json.dumps(basic()));out=td/'failed.step'
            with patch.object(sys,'argv',[str(ROOT/'generate.py'),str(c),str(out)]),patch.object(g,'reimport_step',side_effect=ValueError('injected STEP failure')):
                self.assertEqual(g.main(),2)
            self.assertFalse(out.exists());self.assertFalse(out.with_suffix('.check.json').exists())
    def test_real_new_cli_step(self):
        with tempfile.TemporaryDirectory() as td:
            td=Path(td);c=td/'input.json';cfg=basic();cfg.update(side_cap=True,mounts=True,top=[{'kind':'port','u':.5,'y':0,'size':15}]);c.write_text(json.dumps(cfg))
            out=td/'changed.step'
            r=subprocess.run([sys.executable,str(ROOT/'generate.py'),str(c),str(out),'--mesh',str(td/'mesh.json')],capture_output=True,text=True)
            self.assertEqual(r.returncode,0,r.stderr)
            report=json.loads(out.with_suffix('.check.json').read_text())
            self.assertEqual(report['step_reopened_valid'],report['solids'])
            self.assertTrue(all(x['pass'] for x in report['shell_opening_probes']))
            self.assertTrue((td/'mesh.json').is_file())

if __name__=='__main__':unittest.main(verbosity=2)
