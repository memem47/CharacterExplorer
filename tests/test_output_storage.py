import sys,unittest,copy
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import engine
class OutputStorageTests(unittest.TestCase):
    def test_switch(self):
        w={'16':{'class_type':'SaveImage','inputs':{'images':['15',0],'filename_prefix':'old'},'_meta':{'title':'SaveImage'}}}
        original=copy.deepcopy(w)
        engine.configure_output(w,{},'new')
        self.assertEqual(w['16']['class_type'],'PreviewImage')
        self.assertEqual(w['16']['inputs'],{'images':['15',0]})
        self.assertEqual(engine.normalize_output(copy.deepcopy(w)),engine.normalize_output(copy.deepcopy(original)))
        engine.configure_output(w,{'save_comfy_output':True},'new')
        self.assertEqual(w['16']['class_type'],'SaveImage')
        self.assertEqual(w['16']['inputs']['filename_prefix'],'new')
        self.assertEqual(w['16']['inputs']['images'],['15',0])
    def test_invalid(self):
        with self.assertRaises(ValueError):engine.keep_comfy_output({'save_comfy_output':'false'})
