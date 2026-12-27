import unittest,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import gallery_model as m

class SearchTest(unittest.TestCase):
    def test_terms(self):
        p=Path('example.json');d=dict(positive_prompt='blue hair, scarf',negative_prompt='red hair',genes={'character_name':'Example','shot_mode':'first','camera_distance':'全身'},checkpoint='model.safetensors')
        self.assertTrue(m.matches(p,d,'BLUE HAIR, scarf,-red hair'))
        self.assertFalse(m.matches(p,d,'red hair'))
        self.assertTrue(m.matches(p,d,'red hair',scopes=('negative',)))
        self.assertTrue(m.matches(p,d,'missing,Example',logic='or'))
        self.assertFalse(m.matches(p,d,'missing,Example'))
        self.assertFalse(m.matches(p,d,'',shot='third'))
        self.assertTrue(m.matches(p,d,'',checkpoint='model.safetensors',distance='全身'))
        self.assertFalse(m.matches(p,d,'-scarf'))
