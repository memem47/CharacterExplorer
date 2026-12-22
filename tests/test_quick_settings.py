import sys,unittest,copy,json
from pathlib import Path
REPO=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(REPO/'src'))
import quick_settings as q
import explorer as ex
class QuickTests(unittest.TestCase):
    def setUp(self):
        self.c=json.loads((REPO/'defaults/config.json').read_text(encoding='utf-8'))
        self.lib={p.stem:json.loads(p.read_text(encoding='utf-8')) for p in (REPO/'defaults/prompts').glob('*.json')}
    def test_presets(self):
        for p in q.POSES:
            c=q.apply(self.c,self.lib,p,'標準装備','完全ロボット')
            self.assertNotIn('independent',ex.domains(ex.parser().parse_args([]),c,self.lib)['action_pose'])
            self.assertEqual(q.infer(c,self.lib),(p,'標準装備','完全ロボット'))
        self.assertEqual(self.c['action_pose']['value'],'independent')
    def test_custom_no_change(self):
        self.assertEqual(q.apply(self.c,self.lib),self.c)
    def test_equipment_unchanged(self):
        self.c['asset_type']='sword'
        self.assertEqual(q.apply(self.c,self.lib,'多様な姿勢','重装甲','完全ロボット'),self.c)
    def test_chibi(self):
        self.c['art_style']='chibi4'
        c=q.apply(self.c,self.lib,'多様な姿勢')
        self.assertEqual(c['expression'],'standard')
        self.assertTrue(all(self.lib['action_pose'][k]['group']!='fashion' for k in c['action_pose']['candidates']))
