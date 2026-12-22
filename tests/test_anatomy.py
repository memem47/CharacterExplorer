import sys, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
REPO=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(REPO/'src'),str(REPO/'tools')]
import explorer as ex
from init_local import initialize

class AnatomyTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        root=Path(t.name);initialize(REPO/'defaults',root,'test.safetensors')
        for p in (patch.object(ex,'ROOT',root),patch.object(ex.old,'ROOT',root)):
            p.start();self.addCleanup(p.stop)
    def test_legacy(self):
        _,m=ex.plan(ex.parser().parse_args(['--count','1']))
        self.assertIsNone(m[0]['effective_anatomy'])
    def test_drone(self):
        _,m=ex.plan(ex.parser().parse_args(['--count','1','--anatomy-form','drone','--anatomy-arms','0','--anatomy-head','absent','--pose-preset','標準素体']))
        a=m[0]['effective_anatomy'];p=m[0]['positive_prompt']
        self.assertEqual(a['legs'],0);self.assertEqual(a['neck'],'absent')
        self.assertIsNone(a['mech_left_arm']);self.assertIsNone(a['mech_head'])
        self.assertNotIn('both hands visible',p);self.assertNotIn('standing pose',p)
        self.assertIn('headless manufactured chassis',p);self.assertIn('nude',m[0]['negative_prompt'])
    def test_walker(self):
        _,m=ex.plan(ex.parser().parse_args(['--count','1','--anatomy-form','walker','--anatomy-legs','2']))
        self.assertEqual(m[0]['effective_anatomy']['legs'],4)
        self.assertEqual(m[0]['genes']['anatomy_legs'],2)
    def test_invalid(self):
        c,lib=ex.load();c['anatomy']['enabled']=True;c['anatomy']['mech_head']={'mode':'fixed','value':101}
        with self.assertRaises(ValueError):ex.domains(ex.parser().parse_args([]),c,lib)
