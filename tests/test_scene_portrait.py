import sys, unittest, random
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import scene_explorer as se
import scene_single as single
import scene_camera as camera

class PortraitTests(unittest.TestCase):
    def test_ranges(self):
        for k in ('outfit','equipment','chest_size','color','pose_arms'):
            self.assertFalse(single.visible(k,'顔アップ'))
        for k in ('eye_shape','pupil_shape','nose_shape','face','haircolor'):
            self.assertTrue(single.visible(k,'顔アップ'))
        self.assertTrue(single.visible('chest_size','胸上'))
        self.assertFalse(single.visible('pupil_shape','胸上'))
        self.assertFalse(single.visible('leg_length','胸上'))
    def test_closeup_excludes_free_text(self):
        lib=se.definitions();s=se.sample_state(lib)
        s.update(shot_mode='first',camera_distance='顔アップ',a='adult woman, black dress, sword',a_profile='',a_extra='')
        camera.normalize(s)
        s['single_settings']['eye_shape']={'enabled':True,'values':['アーモンド型']}
        g=se.sample(s,lib,random.Random(42))
        _,p,n=se.camera_prompt(g,lib,lib['single_rules']['safety'])
        self.assertIn('almond-shaped eyes',p)
        self.assertNotIn('black dress',p);self.assertNotIn('sword',p)
        self.assertNotIn('bad hands',n)

    def test_closeup_ignores_old_opt_in_and_shared_comparison_text(self):
        lib=se.definitions();s=se.sample_state(lib)
        s.update(shot_mode='first',camera_distance='顔アップ',a='adult woman, tall black boots',a_extra='long elegant sword, fighting pose',a_profile='')
        camera.normalize(s)
        s['single_settings']['portrait_free_text']={'enabled':True,'values':[]}
        self.assertFalse(single.visible('portrait_free_text','顔アップ'))
        self.assertTrue(single.visible('portrait_free_text','胸上'))
        for wider in (False,True):
            g=se.sample(s,lib,random.Random(42),include_wider=wider)
            effective,p,n=se.camera_prompt(g,lib,lib['single_rules']['safety'])
            for tag in ('tall black boots','long elegant sword','fighting pose'):
                self.assertNotIn(tag,p)
            self.assertEqual(effective['a'],'')
        self.assertIn('tall black boots',s['a'])
        self.assertIn('long elegant sword',s['a_extra'])

    def test_facial_controls(self):
        lib=se.definitions()
        s=se.sample_state(lib)
        s.update(shot_mode='first',camera_distance='顔アップ',a_profile='',a_extra='')
        camera.normalize(s)
        selected={'face':'angry','expression_intensity':'strong','eye_state':'narrowed','mouth_state':'clenched','brow_state':'furrowed','cheek_state':'tears'}
        for k,v in selected.items():
            s['single_settings'][k]={'enabled':True,'values':[v]}
            self.assertTrue(single.visible(k,'顔アップ'))
            self.assertIn(k,single.GROUPS['表情'])
        _,p,n=se.camera_prompt(se.sample(s,lib,random.Random(42)),lib,lib['single_rules']['safety'])
        for k,v in selected.items():
            for tag in lib['single_rules'][k][v]['positive_add']:self.assertIn(tag,p)
        s['single_settings']['eye_state']['enabled']=False
        _,p,_=se.camera_prompt(se.sample(s,lib,random.Random(42)),lib,{})
        self.assertNotIn('narrowed eyes',p)
        for k in single.FACIAL_DETAIL:
            self.assertFalse(single.visible(k,'腰上'))
            self.assertFalse(single.visible(k,'全身'))
        self.assertIn('calm',lib['single_rules']['face'])
        self.assertIn('confident',lib['single_rules']['face'])
    def test_new_facial_axes_default_off(self):
        lib=se.definitions()['single_rules']
        cfg=single.normalize({'face':{'enabled':True,'values':['calm']}},lib)
        self.assertEqual(cfg['face'],{'enabled':True,'values':['calm']})
        for k in set(single.FACIAL_LABELS)-{'face'}:
            self.assertFalse(cfg[k]['enabled'])
