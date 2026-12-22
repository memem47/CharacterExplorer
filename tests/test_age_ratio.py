import sys,json,unittest
from pathlib import Path
REPO=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(REPO/'src'))
import explorer as ex
class AgeRatioTests(unittest.TestCase):
    def setUp(self):
        self.c=json.loads((REPO/'defaults/config.json').read_text(encoding='utf-8'))
        self.lib={p.stem:json.loads(p.read_text(encoding='utf-8')) for p in (REPO/'defaults/prompts').glob('*.json')}
        self.c['age']={'mode':'fixed','value':'中年（50代）'}
        self.c['head_ratio']={'mode':'random','candidates':['6頭身','8頭身']}
    def test_domains(self):
        d=ex.domains(ex.parser().parse_args([]),self.c,self.lib)
        self.assertEqual(d['age'],['中年（50代）'])
        self.assertEqual(d['head_ratio'],['6頭身','8頭身'])
        self.assertIn('adult in their fifties',ex.preview(self.c,self.lib,1)['positive_prompt'])
    def test_chibi(self):
        self.c['art_style']='chibi4'
        d=ex.domains(ex.parser().parse_args([]),self.c,self.lib)
        self.assertNotIn('head_ratio',d)
        p=ex.preview(self.c,self.lib,1)['positive_prompt']
        self.assertIn('four-head-tall',p)
        self.assertNotIn('eight-head-tall',p)
    def test_asset(self):
        self.c['asset_type']='sword'
        d=ex.domains(ex.parser().parse_args([]),self.c,self.lib)
        self.assertNotIn('age',d);self.assertNotIn('head_ratio',d)
