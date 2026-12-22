import sys,unittest,copy,json
from pathlib import Path
REPO=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(REPO/'src'))
import quality
class RefinementTests(unittest.TestCase):
    def setUp(self):
        self.c=json.loads((REPO/'defaults/config.json').read_text(encoding='utf-8'))
        self.w=json.loads((REPO/'defaults/workflows/sdxl_api.json').read_text(encoding='utf-8'))
    def test_graph(self):
        for mode,size,steps,denoise in [('high',(1248,1824),20,.25),('ultra',(1664,2432),30,.3)]:
            c,w=quality.effective(self.c,self.w,mode)
            w['14']['inputs']['seed']=123
            w['18']={'class_type':'Unrelated','inputs':{}}
            result,info=quality.finalize(c,w)
            self.assertEqual((info['width'],info['height']),size)
            self.assertEqual(info['base_width'],832)
            second=info['refinement']['sampler_node'];up=info['refinement']['upscale_node']
            self.assertEqual(result[up]['inputs']['samples'],['14',0])
            self.assertEqual(result[second]['inputs']['latent_image'],[up,0])
            self.assertEqual(result[second]['inputs']['seed'],123)
            self.assertEqual(result[second]['inputs']['positive'],w['14']['inputs']['positive'])
            self.assertEqual(result[second]['inputs']['steps'],steps)
            self.assertEqual(result[second]['inputs']['denoise'],denoise)
            self.assertEqual(result['15']['inputs']['samples'],[second,0])
            self.assertEqual(result['16']['inputs']['images'],['15',0])
            self.assertEqual(result['18'],w['18'])
            self.assertEqual(w['15']['inputs']['samples'],['14',0])
    def test_standard_unchanged(self):
        c,w=quality.effective(self.c,self.w,'standard')
        result,info=quality.finalize(c,w)
        self.assertEqual(result,self.w)
        self.assertIsNone(info['refinement'])
    def test_custom_chain_rejected(self):
        self.w['15']['inputs']['samples']=['99',0]
        with self.assertRaises(ValueError):quality.effective(self.c,self.w,'high')
    def test_old_preset_ignored(self):
        self.c['quality_presets']['ultra']={'scale':1.538,'steps':60}
        c,w=quality.effective(self.c,self.w,'ultra')
        self.assertEqual(w['11']['inputs']['width'],832)
        self.assertEqual(quality.finalize(c,w)[1]['width'],1664)
