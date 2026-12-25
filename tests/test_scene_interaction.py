import sys, unittest, re
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import scene_explorer as se

class InteractionTests(unittest.TestCase):
    def test_default_neutral(self):
        from unittest.mock import patch
        original=se.settings.prompt_definition
        def legacy(root,key):
            data=original(root,key)
            if key=='scene_explorer':
                data['interaction']['剣戟']='the woman and the man clash swords in a graceful duel, crossed blades, dynamic action'
            return data
        with patch.object(se.settings,'prompt_definition',side_effect=legacy):
            lib=se.definitions()
        self.assertEqual(lib['interaction']['剣戟'],'two opponents clash swords in a graceful duel, crossed blades, dynamic action')
        for v in lib['interaction'].values():
            self.assertIsNone(re.search(r'\b(?:woman|man|women|men|male|female)\b',v,re.I))
