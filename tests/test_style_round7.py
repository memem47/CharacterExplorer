import copy,json,sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
import scene_style_study as study
import study_structure

class Round7Tests(unittest.TestCase):
    def test_style_deltas(self):
        spec=json.loads((ROOT/'defaults/prompts/scene_style_round7.json').read_text(encoding='utf-8'))
        styles=json.loads((ROOT/'defaults/prompts/preferred_style.json').read_text(encoding='utf-8'))
        original=copy.deepcopy(styles)
        base=next(iter(styles))
        study.apply_style_variants(styles,spec['styles'])
        self.assertEqual(styles[base],original[base])
        variants=study.variants({},14,spec)
        self.assertEqual([v[0] for v in variants],[f'Y{i:02d}' for i in range(1,9)])
        rules=[styles[v[2]] for v in variants]
        for i,rule in enumerate(rules):
            self.assertEqual('soft pastel colors' in rule['positive_add'],i<6)
            self.assertEqual(rule['negative_add'],original[base]['negative_add'])
        self.assertEqual(set(rules[4]['positive_add']),set(rules[1]['positive_add'])|set(rules[2]['positive_add']))
        self.assertEqual(set(rules[5]['positive_add']),set(rules[1]['positive_add'])|set(rules[3]['positive_add']))
        self.assertIn('soft pastel colors',rules[7]['positive_remove'])
        self.assertEqual(study_structure.items(14),study_structure.items(13))
