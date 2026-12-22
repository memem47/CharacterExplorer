import sys,unittest,random,json
from pathlib import Path
REPO=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(REPO/'src'))
import details
class DetailsTests(unittest.TestCase):
    def setUp(self):
        self.lib={k:json.loads((REPO/'defaults/prompts'/f'{k}.json').read_text(encoding='utf-8')) for k in details.LABELS}
        self.c={'details':{'mode':'random','max_count':2,'selected':{'eye_detail':['星形瞳孔','縦長瞳孔'],'face_detail':['そばかす']}}}
    def test_random(self):
        for i in range(100):
            v=details.sample(self.c,self.lib,random.Random(i))
            self.assertLessEqual(len(v),2)
            self.assertTrue(details.compatible(v,self.lib))
            self.assertEqual(details.inherit(v,self.c,self.lib),v)
    def test_fixed_conflict(self):
        self.c['details']['mode']='fixed'
        with self.assertRaises(ValueError):details.sample(self.c,self.lib,random.Random(1))
    def test_none(self):
        self.assertEqual(details.sample({},self.lib,random.Random(1)),[])
    def test_robot(self):
        self.assertFalse(details.applicable('face_detail',{'form':'robot'},{}))
        self.assertTrue(details.applicable('mechanical_detail',{'form':'robot'},{}))
