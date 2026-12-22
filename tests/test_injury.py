import sys,json,unittest
from pathlib import Path
REPO=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(REPO/'src'))
import explorer as ex
class InjuryTests(unittest.TestCase):
    def setUp(self):
        self.c=json.loads((REPO/'defaults/config.json').read_text(encoding='utf-8'))
        self.lib={p.stem:json.loads(p.read_text(encoding='utf-8')) for p in (REPO/'defaults/prompts').glob('*.json')}
    def test_fixed(self):
        self.c['injury']={'mode':'fixed','value':'かすり傷'}
        m=ex.preview(self.c,self.lib,1)
        self.assertEqual(m['genes']['injury'],'かすり傷')
        self.assertIn('minor superficial scratches',m['positive_prompt'])
        self.assertIn('gore',m['negative_prompt'])
    def test_random(self):
        self.c['injury']={'mode':'random','candidates':['なし','軽傷']}
        self.assertEqual(ex.domains(ex.parser().parse_args([]),self.c,self.lib)['injury'],['なし','軽傷'])
    def test_asset(self):
        self.c['asset_type']='sword'
        self.assertNotIn('injury',ex.domains(ex.parser().parse_args([]),self.c,self.lib))
