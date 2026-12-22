import sys,unittest,json
from pathlib import Path
REPO=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(REPO/'src'))
import explorer as ex
import pose_selection as ps
class PoseSelectionTests(unittest.TestCase):
    def test_three_methods(self):
        c=json.loads((REPO/'defaults/config.json').read_text(encoding='utf-8'))
        lib={p.stem:json.loads(p.read_text(encoding='utf-8')) for p in (REPO/'defaults/prompts').glob('*.json')}
        whole={'mode':'random','candidates':['walking','kick']}
        axes=ex.pg.PRESETS['ダイナミック・ランダム']
        for method in ('legacy','whole','independent'):
            result=ps.apply(c,method,c['pose'],whole,axes)
            self.assertEqual(ps.infer(result),method)
            self.assertEqual(result['gui_whole_pose'],whole)
            d=ex.domains(ex.parser().parse_args([]),result,lib)
            self.assertEqual('pose' in d,method=='legacy')
            self.assertEqual('pose_dynamic' in d,method=='independent')
            self.assertEqual(d['action_pose'],['walking','kick'] if method=='whole' else ['independent'])
    def test_mixed_migration(self):
        c={'action_pose':{'mode':'random','candidates':['independent','kick']}}
        self.assertEqual(ps.infer(c),'whole')
        self.assertEqual(ps.whole_settings(c,{'kick':{}})['candidates'],['kick'])
