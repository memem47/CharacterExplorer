import sys,unittest,json
from pathlib import Path
REPO=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(REPO/'src'))
import explorer as ex
class PromptTraceTests(unittest.TestCase):
    def test_preview(self):
        c=json.loads((REPO/'defaults/config.json').read_text(encoding='utf-8'))
        lib={p.stem:json.loads(p.read_text(encoding='utf-8')) for p in (REPO/'defaults/prompts').glob('*.json')}
        c['hairstyle']={'mode':'fixed','value':'short'}
        result=ex.preview(c,lib,123)
        self.assertIn('short hair',result['positive_prompt'])
        self.assertTrue(any(t['source']=='hairstyle.json / short' and 'short hair' in t['positive_add'] for t in result['prompt_trace']))
        self.assertEqual(result,ex.preview(c,lib,123))
