import sys, unittest, copy, json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import scene_policy as policy
import scene_hand_trial as hand

class PolicyIdsTests(unittest.TestCase):
    def test_default_english(self):
        data=policy.load()
        self.assertTrue(json.dumps(data,ensure_ascii=False).isascii())
        self.assertEqual(data['hand']['normal']['interaction'],'sword_duel')
        self.assertEqual(data['hand']['normal']['camera_distance'],'waist_up')
    def test_legacy(self):
        data=policy.load()
        old=copy.deepcopy(data)
        for k in ('full_interaction','legacy_interaction_replace'):
            old[k]['剣戟']=old[k].pop('sword_duel')
        old['legacy_camera_defaults']['first']['全身']=old['legacy_camera_defaults']['first'].pop('full_body')
        old['hand']['normal'].update(interaction='剣戟',camera_distance='腰上')
        self.assertEqual(policy.normalize_ids(old),data)
        self.assertIn('剣戟',old['full_interaction'])
    def test_normal(self):
        data=policy.load()
        g=dict(shot_mode='third',interaction='剣戟',camera_distance='腰上')
        self.assertEqual(hand.normal('base','negative',g,data),hand.variant('AD','base','negative',g,data))
        self.assertEqual(hand.normal('base','negative',dict(g,camera_distance='全身'),data),('base','negative'))
