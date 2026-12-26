import json,sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
import study_structure as sr
import scene_style_study as study

class Round6Tests(unittest.TestCase):
    def test_conditions(self):
        spec=json.loads((ROOT/'defaults/prompts/scene_style_round6.json').read_text(encoding='utf-8'))
        variants=study.variants({},13,spec)
        self.assertEqual([v[0] for v in variants],[f'X{i:02d}' for i in range(1,9)])
        self.assertEqual(len(spec['cases']),2)
        self.assertTrue(all(v['source']==spec['styles'][1]['source'] and v['positive_append'] for v in spec['styles'][2:]))
        self.assertIn('standing',spec['cases'][1]['pose'])
    def test_structure(self):
        self.assertEqual(sr.items(13),sr.items(12))
