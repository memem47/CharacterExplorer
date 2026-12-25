import sys,unittest,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import scene_profiles as sp
import scene_explorer as se

class SceneProfileTests(unittest.TestCase):
    def test_roundtrip_and_repair(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);lib=se.definitions(root);s=se.sample_state(lib,root=root)
            s.update(shot_mode='first',camera_distance='顔アップ',compare_n=7,check_n=2,hand_distance='全身')
            se.camera.normalize(s)
            s['single_settings']['eye_shape']={'enabled':True,'values':['アーモンド型']}
            path=sp.save('顔設定',s,lib,root)
            self.assertEqual(sp.listing(root),['顔設定'])
            restored,changes=sp.load('顔設定',lib,root)
            self.assertEqual(restored['compare_n'],7)
            self.assertEqual(restored['single_settings']['eye_shape'],s['single_settings']['eye_shape'])
            self.assertEqual(changes,[])
            raw=se.settings.read(path);raw['settings']['obsolete']=1
            raw['settings']['single_settings']['eye_shape']['values']=['deleted candidate']
            raw['settings']['single_settings']['removed_axis']={'enabled':True}
            del raw['settings']['single_settings']['nose_shape']
            raw['settings']['style']=['deleted style']
            se.engine.save_json(path,raw)
            before=path.read_bytes()
            restored,changes=sp.load('顔設定',lib,root)
            self.assertNotIn('obsolete',restored)
            self.assertNotIn('removed_axis',restored['single_settings'])
            self.assertIn('nose_shape',restored['single_settings'])
            self.assertTrue(restored['single_settings']['eye_shape']['values'])
            self.assertTrue(changes)
            self.assertEqual(path.read_bytes(),before)
