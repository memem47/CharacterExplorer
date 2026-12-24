import sys,unittest,random
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import scene_explorer as se
class SceneExplorerTests(unittest.TestCase):
    def test_default_and_prompt(self):
        lib=se.definitions()
        se.validate(se.DEFAULTS,lib)
        a=se.sample(se.DEFAULTS,lib,random.Random(42))
        b=se.sample(se.DEFAULTS,lib,random.Random(42))
        self.assertEqual(a,b)
        p,n=se.prompt(a,lib,{'positive_add':['adult character'],'negative_add':['gore']})
        self.assertIn('two distinct adult characters',p)
        self.assertIn('character A:',p)
        self.assertIn('character B:',p)
        self.assertNotIn('solo',p)
        self.assertIn('gore',n)
    def test_empty_axis(self):
        with self.assertRaises(ValueError):se.validate(dict(se.DEFAULTS,interaction=[]),se.definitions())
    def test_shared_sample(self):
        lib=se.definitions()
        s=se.sample_state(lib)
        g=se.sample(s,lib,random.Random(42))
        p,n=se.prompt(g,lib,{'positive_add':[],'negative_add':['gore']})
        self.assertIn('delicate flowing contours',p)
        self.assertIn('translucent watercolor-like washes',p)
        self.assertIn('overgrown ruined city',p)
        self.assertIn('bulky mecha',n)
        self.assertNotIn('large red armored humanoid robot',p)
    def test_legacy_style_migration(self):
        lib=se.definitions()
        s=se.normalize_state(dict(se.DEFAULTS,style=['アニメ']),lib)
        self.assertEqual(s['style'],['アニメ・セル画'])
