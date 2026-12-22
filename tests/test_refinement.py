"""Regression: obsolete refinement config must not add sampler nodes."""
import sys,unittest,json
from pathlib import Path
REPO=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(REPO/'src'))
import quality
class SinglePassTests(unittest.TestCase):
    def test_no_refinement(self):
        c=json.loads((REPO/'defaults/config.json').read_text(encoding='utf-8'))
        w=json.loads((REPO/'defaults/workflows/sdxl_api.json').read_text(encoding='utf-8'))
        c['refinement_presets']={'ultra':{'scale':2,'steps':30,'denoise':.3}}
        for mode in quality.MODES:
            cc,ww=quality.effective(c,w,mode)
            result,info=quality.finalize(cc,ww)
            self.assertEqual(set(result),set(w))
            self.assertEqual(result['15']['inputs']['samples'],['14',0])
            self.assertEqual(info['method'],'single_pass')
            self.assertIsNone(info['refinement'])
