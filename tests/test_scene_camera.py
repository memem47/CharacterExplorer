import sys,unittest,random
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import scene_camera as c
import scene_explorer as se

class CameraTests(unittest.TestCase):
    def test_modes(self):
        lib=se.definitions()
        for mode in c.MODES:
            for distance in c.DISTANCES[mode]:
                s=se.sample_state(lib);s.update(shot_mode=mode,camera_distance=distance)
                c.normalize(s)
                if mode=='first':s['b']='';s['b_profile']=''
                se.validate(s,lib)
                g=se.sample(s,lib,random.Random(42))
                g,p,n=se.camera_prompt(g,lib,{'positive_add':['adult character'],'negative_add':['gore']})
                self.assertIn(lib['camera']['shots'][mode][distance],p)
                if mode=='first' and distance=='全身':
                    self.assertIn('full body',p);self.assertIn('cropped',n);self.assertIn('out of frame',n)
                self.assertEqual((s['width'],s['height']),c.SIZES[mode])
                self.assertIn('gore',n)
                if mode=='first':
                    self.assertNotIn('b',g);self.assertIn('solo',p);self.assertIn('looking at viewer',p)
                    self.assertNotIn('character B:',p);self.assertNotIn('two distinct adult characters',p)
                else:self.assertIn('character B:',p)
    def test_legacy(self):
        self.assertEqual(c.normalize({'composition':['左右・全身']})['camera_distance'],'全身')

    def test_old_local_camera_definition(self):
        lib=se.definitions()['camera']
        del lib['shots']['first']['全身']
        self.assertIn('full body',c.validate_definition(lib)['shots']['first']['全身'])
        self.assertNotIn('全身',lib['shots']['first'])
