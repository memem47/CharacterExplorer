import sys,unittest,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import prompt_composer as pc

class ComposerTest(unittest.TestCase):
    def test_tags(self):
        self.assertEqual(pc.tags('a, (b,c:1.2), d'),['a','(b,c:1.2)','d'])
    def test_compose(self):
        with tempfile.TemporaryDirectory() as tmp:
            parts={k:pc.part() for k in pc.AXES}
            parts['view']=pc.part('solo, close-up',mode='first',distance='顔アップ')
            parts['character']=pc.part('blue hair, cel shading')
            parts['style']=pc.part('soft shading',pr='cel shading')
            result=pc.compose(parts,Path(tmp))
            self.assertIn('cel shading',result['positive'])
            self.assertIn('soft shading',result['positive'])
            self.assertNotIn('head to toe',pc.tags(result['positive']))
            self.assertTrue(any('REMOVE' in t for t in result['trace']))
