import unittest
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import model_profiles

class ModelProfilesTest(unittest.TestCase):
    def test_configuration(self):
        data=model_profiles.load()
        w={'17':{'inputs':{'ckpt_name':'original.safetensors'}},'14':{'inputs':{}}}
        c={'cfg':[5.0],'steps':[32]}
        model_profiles.configure(w,c,'anime',data['anime'])
        self.assertEqual(w['17']['inputs']['ckpt_name'],'original.safetensors')
        model_profiles.configure(w,c,'real',data['real'])
        self.assertEqual(w['17']['inputs']['ckpt_name'],'sd_xl_base_1.0.safetensors')
        self.assertEqual(c['cfg'],[6])
    def test_styles_separate(self):
        data=model_profiles.load()
        self.assertEqual(model_profiles.styles({'original':{}},'anime',data),{'original':{}})
        self.assertNotIn('original',model_profiles.styles({'original':{}},'real',data))
