import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import scene_genes as sg
class SceneTests(unittest.TestCase):
    def test_migrate(self):
        c=sg.migrate({})
        self.assertEqual(c['background']['value'],'白一色')
        self.assertEqual(c['equipment']['value'],'なし')
    def test_clear(self):
        p=['adult character','plain background','(white background:1.3)','opaque clothing'];n=['white background','gore']
        sg.clear_background(p,n)
        self.assertEqual(p,['adult character','opaque clothing'])
        self.assertEqual(n,['gore'])
    def test_arms(self):
        self.assertTrue(sg.equipment_allowed(None))
        self.assertFalse(sg.equipment_allowed({'arms':0}))
        self.assertTrue(sg.equipment_allowed({'arms':2}))

    def test_custom_background_names(self):
        lib={'background':{'white':{'positive_add':['plain white background']},'city':{}}}
        sg.validate(lib)
        c={}
        self.assertTrue(sg.repair_defaults(c,lib))
        self.assertEqual(c['background'],{'mode':'fixed','value':'white'})
        self.assertNotIn('白一色',lib['background'])
    def test_custom_only(self):
        lib={'background':{'研究室':{}}}
        sg.validate(lib)
        c={}
        self.assertTrue(sg.repair_defaults(c,lib))
        self.assertEqual(c['background']['value'],'研究室')
    def test_effect_default(self):
        c=sg.migrate({})
        self.assertEqual(c['effect']['value'],'なし')
        sg.validate({'effect':{'炎':{'positive_add':['flame aura']}}})
    def test_existing_selection(self):
        c={'background':{'mode':'random','candidates':['city','white']}}
        self.assertEqual(sg.repair_defaults(c,{'background':{'city':{},'white':{}}}),[])
        self.assertEqual(c['background']['candidates'],['city','white'])

    def test_scene_default_and_rules(self):
        self.assertEqual(sg.migrate({})['scene'],{'mode':'fixed','value':'なし'})
        import settings
        lib={'scene':settings.read(settings.REPO/'defaults/prompts/scene.json')}
        sg.validate(lib)
        self.assertEqual(lib['scene']['なし'],{})
        self.assertIn('戦闘シーン',lib['scene'])
        self.assertIn('くつろぎ',lib['scene'])
