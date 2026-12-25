import sys,unittest,random
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import scene_single as single
import scene_explorer as se

class SingleTests(unittest.TestCase):
    def test_disabled_and_distance(self):
        lib=se.definitions()['single_rules']
        cfg=single.normalize({},lib)
        for v in cfg.values():v['enabled']=False
        self.assertEqual(single.sample({'single_settings':cfg},lib,random.Random(1)),{})
        self.assertFalse(single.visible('leg_length','腰上'))
        self.assertTrue(single.visible('leg_length','全身'))
        p=['original'];n=['original negative']
        self.assertEqual(single.apply(p,n,{},lib,'全身'),[])
        self.assertEqual(p,['original']);self.assertEqual(n,['original negative'])
    def test_isolation(self):
        lib=se.definitions();s=se.sample_state(lib)
        g=se.sample(s,lib,random.Random(1))
        g['shot_mode']='third'
        safety=lib['single_rules']['safety']
        _,p,n=se.camera_prompt(g,lib,safety)
        g['single_selected']={'haircolor':next(iter(lib['single_rules']['haircolor']))}
        _,p2,n2=se.camera_prompt(g,lib,safety)
        self.assertEqual((p,n),(p2,n2))

    def test_clear_selection_is_preserved_and_not_sampled(self):
        lib=se.definitions()['single_rules']
        cfg=single.normalize({'face':{'enabled':True,'values':[]}},lib)
        self.assertEqual(cfg['face'],{'enabled':True,'values':[]})
        self.assertNotIn('face',single.sample({'single_settings':cfg},lib,random.Random(1)))
        cfg['face']['values']=single.choices(lib,'face')
        selected=single.sample({'single_settings':cfg},lib,random.Random(1))
        self.assertIn(selected['face'],cfg['face']['values'])
        self.assertTrue(single.normalize({'face':{'enabled':True,'values':['removed option']}},lib)['face']['values'])
