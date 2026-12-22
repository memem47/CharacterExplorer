import sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
REPO=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(REPO/'src'),str(REPO/'tools')]
import explorer as ex
from init_local import initialize

class AssetTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        root=Path(t.name);initialize(REPO/'defaults',root,'test.safetensors')
        for p in (patch.object(ex,'ROOT',root),patch.object(ex.old,'ROOT',root)):
            p.start();self.addCleanup(p.stop)
    def test_all_types_and_styles(self):
        for kind in ex.assets.TYPES:
            for style in ex.assets.STYLES:
                _,plans=ex.plan(ex.parser().parse_args(['--count','1','--asset-type',kind,'--art-style',style]))
                m=plans[0];self.assertEqual(m['asset_type'],kind);self.assertEqual(m['art_style'],style)
                if kind!='character':
                    self.assertNotIn('gender',m['genes']);self.assertIn('single isolated fictional',m['positive_prompt'])
    def test_fixed_equipment(self):
        _,plans=ex.plan(ex.parser().parse_args(['--count','3','--asset-type','sword','--asset-shapes','straight','--asset-colors','gold','--asset-materials','metal','--gear-low','90','--gear-high','90']))
        for m in plans:
            self.assertIn('straight energy blade',m['positive_prompt']);self.assertEqual(m['genes']['gearquality'],90)
    def test_pixel_and_quality(self):
        _,m=ex.plan(ex.parser().parse_args(['--count','1','--asset-type','shield','--art-style','pixel','--quality','standard']))
        self.assertEqual((m[0]['width'],m[0]['height']),(512,512))
    def test_wrong_parent_type(self):
        with patch.object(ex,'catalog',return_value=[(ex.ROOT/'old.json',{'rating':5,'genes':{'color':'navy'}})]):
            with self.assertRaises(ValueError):ex.plan(ex.parser().parse_args(['--count','1','--asset-type','sword','--evolve']))
