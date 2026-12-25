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
