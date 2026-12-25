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

    def test_first_person_action(self):
        lib=se.definitions()
        state=se.sample_state(lib)
        key='first_person_action'
        self.assertFalse(state['single_settings'][key]['enabled'])
        state['single_settings'][key]={'enabled':True,'values':['conversation','receive_key']}
        rng=random.Random(42)
        seen=set()
        for _ in range(40):
            selected=single.sample(state,lib['single_rules'],rng)
            action=selected[key]
            seen.add(action)
            for distance in ('顔アップ','胸上','腰上','全身'):
                g=se.sample(state,lib,random.Random(7))
                g.update(shot_mode='first',camera_distance=distance,single_selected=selected)
                effective,p,n=se.camera_prompt(g,lib,lib['single_rules']['safety'])
                for tag in lib['single_rules'][key][action]['positive_add']:self.assertIn(tag,p)
                self.assertEqual(effective['single_selected'][key],action)
        self.assertEqual(seen,{'conversation','receive_key'})
        g=se.sample(state,lib,random.Random(7))
        g.update(shot_mode='third',camera_distance='腰上',single_selected={key:'receive_key'})
        effective,p,n=se.camera_prompt(g,lib,{})
        self.assertNotIn('character extending a key toward the viewer',p)
        self.assertNotIn('single_selected',effective)
        state['single_settings'][key]['values']=[]
        self.assertNotIn(key,single.sample(state,lib['single_rules'],rng))
