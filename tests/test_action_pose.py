import sys, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
REPO=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(REPO/'src'),str(REPO/'tools')]
import explorer as ex
from init_local import initialize

class ActionPoseTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        root=Path(t.name);initialize(REPO/'defaults',root,'test.safetensors')
        for p in (patch.object(ex,'ROOT',root),patch.object(ex.old,'ROOT',root)):
            p.start();self.addCleanup(p.stop)
    def test_library(self):
        c,lib=ex.load()
        self.assertEqual(len(lib['action_pose']),40)
        _,m=ex.plan(ex.parser().parse_args(['--count','2','--action-poses','kick','--expression','combat']))
        for x in m:
            self.assertIn('high martial arts kick',x['positive_prompt'])
            self.assertNotIn('relaxed standing pose',x['positive_prompt'])
    def test_filter_and_reject(self):
        _,m=ex.plan(ex.parser().parse_args(['--count','8','--action-poses','runway','guard','--expression','standard']))
        self.assertTrue(all(x['genes']['action_pose']=='guard' for x in m))
        with self.assertRaises(ValueError):
            ex.plan(ex.parser().parse_args(['--count','1','--action-poses','runway','--expression','standard']))
    def test_fashion(self):
        _,m=ex.plan(ex.parser().parse_args(['--count','1','--action-poses','runway','--expression','fashion']))
        self.assertIn('elegant runway stance',m[0]['positive_prompt'])
        self.assertIn('nude',m[0]['negative_prompt'])
    def test_robot(self):
        _,m=ex.plan(ex.parser().parse_args(['--count','1','--action-poses','kick','--anatomy-form','drone']))
        self.assertNotIn('high martial arts kick',m[0]['positive_prompt'])
        self.assertIn('dynamic mechanical chassis orientation',m[0]['positive_prompt'])
