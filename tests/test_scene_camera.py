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

    def test_custom_composition_and_distance(self):
        lib=se.definitions()
        s=se.sample_state(lib)
        lib['composition']['custom angle']='oblique camera angle, diagonal arrangement'
        s.update(shot_mode='third',camera_distance='腰上',composition=['custom angle'])
        c.normalize(s)
        g=se.sample(s,lib,random.Random(42))
        _,p,_=se.camera_prompt(g,lib,{})
        self.assertIn('oblique camera angle, diagonal arrangement',p)
        self.assertIn(lib['camera']['shots']['third']['腰上'],p)
        self.assertEqual(lib['composition']['custom angle'],'oblique camera angle, diagonal arrangement')
    def test_legacy_composition_does_not_override_distance(self):
        lib=se.definitions()
        s=se.sample_state(lib)
        s.update(shot_mode='third',camera_distance='全身',composition=['上半身'])
        s.pop('camera_angle',None)
        s=se.normalize_state(s,lib)
        g=se.sample(s,lib,random.Random(42))
        _,p,_=se.camera_prompt(g,lib,{})
        self.assertNotIn('both upper bodies visible',p)
        self.assertIn(lib['camera']['shots']['third']['全身'],p)

    def test_independent_axes(self):
        lib=se.definitions()
        s=se.sample_state(lib)
        s.update(shot_mode='third',camera_distance='腰上',composition=['left_right'],camera_angle=['high'])
        g=se.sample(s,lib,random.Random(42))
        _,p,_=se.camera_prompt(g,lib,{})
        for text in (lib['camera']['shots']['third']['腰上'],lib['composition']['left_right'],lib['camera_angle']['high']):
            self.assertIn(text,p)
        self.assertEqual(lib['composition']['left_right'],'character A on the left, character B on the right')
    def test_old_angle_migration(self):
        lib=se.definitions()
        s=se.sample_state(lib)
        s.pop('camera_angle');s['composition']=['俯瞰']
        repaired=se.normalize_state(s,lib)
        self.assertEqual(repaired['composition'],['unspecified'])
        self.assertEqual(repaired['camera_angle'],['high'])
