import sys,unittest,json
from pathlib import Path
REPO=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(REPO/'src'))
import explorer as ex
import body_genes as bg
class BodyTests(unittest.TestCase):
    def setUp(self):
        self.c=json.loads((REPO/'defaults/config.json').read_text(encoding='utf-8'))
        self.lib={p.stem:json.loads(p.read_text(encoding='utf-8')) for p in (REPO/'defaults/prompts').glob('*.json')}
    def test_default(self):
        bg.validate(self.lib)
        self.assertFalse(set(bg.KEYS)&set(ex.preview(self.c,self.lib,123)['genes']))
    def test_fixed(self):
        bg.apply_preset(self.c,self.lib,'アスリート')
        self.c['muscle']={'mode':'fixed','value':'高め'}
        x=ex.preview(self.c,self.lib,123)
        self.assertEqual(x['genes']['muscle'],'高め')
        self.assertIn('well-developed musculature',x['positive_prompt'])
        self.assertEqual(x['genes']['shoulder_width'],'やや広め')
        self.assertNotIn('body_preset',x['genes'])
        self.assertNotIn('athletic build',x['positive_prompt'])
    def test_random(self):
        self.c['shoulder_width']={'mode':'random','candidates':['狭め','広め']}
        self.assertEqual({ex.preview(self.c,self.lib,i)['genes']['shoulder_width'] for i in range(40)},{'狭め','広め'})
    def test_robot(self):
        self.assertEqual(list(bg.applied({'muscle':'高め'},self.lib,{'form':'robot'})),[])
    def test_local_rule(self):
        self.lib['muscle']['標準']={'positive_add':['custom balanced physique']}
        self.c['muscle']={'mode':'fixed','value':'標準'}
        self.assertIn('custom balanced physique',ex.preview(self.c,self.lib,123)['positive_prompt'])
    def test_migrate(self):
        self.c['body_preset']={'mode':'fixed','value':'アスリート'}
        self.c['muscle']={'mode':'fixed','value':'高め'}
        bg.migrate(self.c,self.lib)
        self.assertNotIn('body_preset',self.c)
        self.assertEqual(self.c['muscle']['value'],'高め')
        self.assertEqual(self.c['shoulder_width']['value'],'やや広め')
    def test_reset(self):
        bg.apply_preset(self.c,self.lib,'筋肉質')
        bg.apply_preset(self.c,self.lib,'指定なし')
        self.assertTrue(all(self.c[k]['value']==bg.DEFAULT for k in bg.KEYS))
