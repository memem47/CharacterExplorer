import sys,unittest,json,copy
from pathlib import Path
REPO=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(REPO/'src'))
import explorer as ex
class RenderStyleTests(unittest.TestCase):
    def setUp(self):
        self.c=json.loads((REPO/'defaults/config.json').read_text(encoding='utf-8'))
        self.lib={p.stem:json.loads(p.read_text(encoding='utf-8')) for p in (REPO/'defaults/prompts').glob('*.json')}
    def test_default(self):
        self.assertNotIn('render_style',ex.preview(self.c,self.lib,123)['genes'])
    def test_fixed(self):
        self.c['render_style']={'mode':'fixed','value':'リアル・写実イラスト'}
        x=ex.preview(self.c,self.lib,123)
        self.assertEqual(x['genes']['render_style'],'リアル・写実イラスト')
        self.assertIn('realistic illustration',x['positive_prompt'])
        self.assertNotIn('cel shading',x['positive_prompt'].split(', '))
        self.assertIn('nonsexual character design',x['positive_prompt'])
    def test_random(self):
        vals=['漫画・力強いペンタッチ','幻想・精密絵画']
        self.c['render_style']={'mode':'random','candidates':vals}
        self.assertEqual({ex.preview(self.c,self.lib,i)['genes']['render_style'] for i in range(30)},set(vals))
    def test_pixel(self):
        self.c['art_style']='pixel'
        self.c['render_style']={'mode':'fixed','value':'リアル・写実イラスト'}
        self.assertNotIn('render_style',ex.preview(self.c,self.lib,123)['genes'])
    def test_custom_legacy(self):
        self.lib['render_style']['従来の画風']={'positive_add':['custom ink texture']}
        self.assertIn('custom ink texture',ex.preview(self.c,self.lib,123)['positive_prompt'])
        self.c['art_style']='pixel'
        self.assertNotIn('custom ink texture',ex.preview(self.c,self.lib,123)['positive_prompt'])
