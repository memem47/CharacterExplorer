import sys,tempfile,unittest,json
from pathlib import Path
REPO=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(REPO/'tools'))
from reset_prompt_settings import reset
class ResetTests(unittest.TestCase):
    def test_preserve_runtime(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);(root/'prompts').mkdir();(root/'prompts/color.json').write_text('{}')
            (root/'config.json').write_text(json.dumps({'color':{'mode':'fixed','value':'old'},'count':999,'workflow':'workflows/custom.json'}))
            (root/'experiments').mkdir();(root/'experiments/test.png').write_bytes(b'original')
            backup=reset(root,REPO/'defaults')
            c=json.loads((root/'config.json').read_text(encoding='utf-8'))
            self.assertEqual(c['count'],999);self.assertEqual(c['workflow'],'workflows/custom.json')
            self.assertEqual(c['color'],json.loads((REPO/'defaults/config.json').read_text(encoding='utf-8'))['color'])
            self.assertTrue((backup/'prompts/color.json').exists())
            self.assertFalse((root/'prompts').exists())
            self.assertEqual((root/'experiments/test.png').read_bytes(),b'original')
