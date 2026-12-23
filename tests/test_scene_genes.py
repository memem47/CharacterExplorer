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
