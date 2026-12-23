import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import profiles,gallery_model
class SharedTests(unittest.TestCase):
    def test_profile_storage(self):
        data={'config':{'exposure':{'mode':'fixed','value':'A'}},'prompts':{'exposure':[]},'workflow':{},'asset_workflows':{}}
        saved=profiles.stored_snapshot(data)
        self.assertNotIn('prompts',saved)
        self.assertIn('prompts',data)
        self.assertEqual(saved['config'],data['config'])
    def test_groups(self):
        lines=gallery_model.info_lines(Path('a/0001.json'),{'genes':{'outfit':'legacy','exposure':'A','color':'blue','material':'matte','haircolor':'red','pose_custom':'x','unknown':'y'},'quality':'high','art_style':'normal'})
        self.assertLess(lines.index('画質: high'),lines.index('―― 衣装・装備 ――'))
        self.assertEqual(lines[lines.index('露出: A'):lines.index('露出: A')+4],['露出: A','衣装: legacy','衣装色: blue','衣装材質: matte'])
        self.assertIn('unknown: y',lines)
        self.assertNotIn('―― 機械化・構造 ――',lines)
