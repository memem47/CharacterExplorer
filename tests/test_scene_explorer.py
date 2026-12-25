import sys,unittest,random
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import scene_explorer as se
class SceneExplorerTests(unittest.TestCase):
    def test_default_and_prompt(self):
        lib=se.definitions()
        se.validate(se.sample_state(lib),lib)
        a=se.sample(se.sample_state(lib),lib,random.Random(42))
        b=se.sample(se.sample_state(lib),lib,random.Random(42))
        self.assertEqual(a,b)
        p,n=se.prompt(a,lib,{'positive_add':['adult character'],'negative_add':['gore']})
        self.assertIn('two distinct adult characters',p)
        self.assertIn('character A:',p)
        self.assertIn('character B:',p)
        self.assertNotIn('solo',p)
        self.assertIn('gore',n)
    def test_fixed_scene_settings(self):
        lib=se.definitions();s=se.normalize_state(dict(se.sample_state(lib),width=2064,height=1184,quality='ultra'),lib)
        self.assertEqual((s['width'],s['height'],s['quality']),(1536,1024,'standard'))
        se.validate(s,lib)
    def test_empty_axis(self):
        lib=se.definitions()
        with self.assertRaises(ValueError):se.validate(dict(se.sample_state(lib),interaction=[]),lib)
    def test_shared_sample(self):
        lib=se.definitions()
        s=se.sample_state(lib)
        g=se.sample(s,lib,random.Random(42))
        p,n=se.prompt(g,lib,{'positive_add':[],'negative_add':['gore']})
        self.assertIn('delicate flowing contours',p)
        self.assertIn('translucent watercolor-like washes',p)
        self.assertEqual(g['background'],'white')
        self.assertIn('bulky mecha',n)
        self.assertNotIn('large red armored humanoid robot',p)
    def test_legacy_style_migration(self):
        lib=se.definitions()
        s=se.normalize_state(dict(se.sample_state(lib),style=['アニメ']),lib)
        self.assertEqual(s['style'],['アニメ・セル画'])
    def test_local_replaces_shared_and_base(self):
        import tempfile,json
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);folder=root/'prompts';folder.mkdir()
            (folder/'background.json').write_text(json.dumps({'custom':{'positive_add':['custom landscape']}}),encoding='utf-8')
            (folder/'scene_base.json').write_text(json.dumps({'positive':['custom base'],'negative':['custom negative']}),encoding='utf-8')
            lib=se.definitions(root)
            self.assertEqual(list(lib['background']),['custom'])
            s=se.sample_state(lib,root=root)
            self.assertEqual(s['background'],['custom'])
            p,n=se.prompt(se.sample(s,lib,random.Random(42),root),lib,{})
            self.assertIn('custom base',p)
            self.assertNotIn('two distinct adult characters',p)
            self.assertIn('custom negative',n)
            self.assertIn('worst quality',n) # supplied by the independent shared quality definition
    def test_local_preset_replacement(self):
        import tempfile,json
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);folder=root/'prompts';folder.mkdir()
            lib=se.definitions(root)
            state=se.sample_state(lib,root=root);state['a']='adult knight'
            (folder/'scene_presets.json').write_text(json.dumps({'default':'custom','presets':{'custom':state}}),encoding='utf-8')
            self.assertEqual(list(se.presets(root)['presets']),['custom'])
            self.assertEqual(se.load_state(root)['a'],'adult knight')

    def test_legacy_face_settings_ignored(self):
        lib=se.definitions()
        state=se.sample_state(lib)
        state.update(face_enabled=True,face_denoise=.5,face_model='bbox/face_yolov8m.pt')
        normalized=se.normalize_state(state,lib)
        for key in ('face_enabled','face_denoise','face_model'):
            self.assertNotIn(key,normalized)
        se.validate(normalized,lib)
        self.assertTrue(state['face_enabled'])
