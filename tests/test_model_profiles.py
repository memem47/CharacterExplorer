import unittest
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import model_profiles

class ModelProfilesTest(unittest.TestCase):
    def test_only_anime(self):
        data=model_profiles.load()
        self.assertEqual(set(data),{'anime'})
        for old in ('real','juggernaut'):
            key,rule=model_profiles.profile({'model_profile':old})
            self.assertEqual(key,'anime')
            w={'17':{'inputs':{'ckpt_name':'original.safetensors'}},'14':{'inputs':{}}}
            c={'cfg':[5.0],'steps':[32]}
            model_profiles.configure(w,c,key,rule)
            self.assertEqual(w['17']['inputs']['ckpt_name'],'original.safetensors')
            self.assertEqual(c['cfg'],[5.0])
    def test_styles(self):
        self.assertEqual(model_profiles.styles({'original':{}},'anime',model_profiles.load()),{'original':{}})
