import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import study_structure as sr

class Round5Tests(unittest.TestCase):
    def test_background_and_effects_independent_of_preference(self):
        values={k:'ok' for k in sr.items(12)}
        values['background']='bad'
        row=dict(available=True,rating=5,genes={'study_character_index':1},study_structure_review=values)
        result=sr.summary([row])
        self.assertEqual(result['items']['background']['bad'],1)
        self.assertEqual(result['overall']['bad'],1)
        self.assertEqual(result['normal_rated'],0)
    def test_legacy_items_unchanged(self):
        values={k:'ok' for k in sr.ITEMS}
        result=sr.summary([dict(available=True,rating=4,study_structure_review=values)])
        self.assertEqual(result['overall']['ok'],1)
        self.assertNotIn('background',result['items'])
