import sys, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
REPO=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(REPO/'src'),str(REPO/'tools')]
import explorer as ex
from init_local import initialize

class OutfitTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        root=Path(t.name)
        initialize(REPO/'defaults',root,'test.safetensors')
        for p in (patch.object(ex,'ROOT',root),patch.object(ex.old,'ROOT',root)):
            p.start();self.addCleanup(p.stop)
    def test_quality_and_outfit(self):
        _,plans=ex.plan(ex.parser().parse_args(['--count','2','--outfits','combat','--gear-low','80','--gear-high','100']))
        for m in plans:
            self.assertIn('modular armored combat suit',m['positive_prompt'])
            self.assertIn('high-end futuristic equipment',m['positive_prompt'])
            self.assertNotIn('short-sleeved futuristic suit',m['positive_prompt'])
            self.assertNotIn('full-length futuristic suit',m['positive_prompt'])
    def test_base_suit_and_expression(self):
        _,plans=ex.plan(ex.parser().parse_args(['--count','1','--outfits','base_suit','--expression','fashion']))
        m=plans[0]
        self.assertIn('opaque neutral full-body reference suit',m['positive_prompt'])
        self.assertIn('adult fashion editorial styling',m['positive_prompt'])
        self.assertNotIn('equipment,',m['positive_prompt'])
        self.assertNotIn('expression',m['genes'])
        self.assertEqual(m['expression'],'fashion')
        self.assertIn('nude',m['negative_prompt'])
    def test_legacy(self):
        _,plans=ex.plan(ex.parser().parse_args(['--count','1','--outfits','legacy','--low','0','--high','0']))
        self.assertIn('full-length futuristic suit',plans[0]['positive_prompt'])
