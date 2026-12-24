import sys,unittest,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import scene_face,image_quality
class Tests(unittest.TestCase):
    def test_graph(self):
        w=json.loads((Path(__file__).resolve().parents[1]/'defaults/workflows/sdxl_api.json').read_text())
        self.assertIsNone(scene_face.extend(w,scene_face.DEFAULTS,'p','n')[1])
        x,m=scene_face.extend(w,dict(scene_face.DEFAULTS,face_enabled=True),'p','n')
        self.assertEqual(w['16']['inputs']['images'],['15',0])
        self.assertEqual(x['16']['inputs']['images'],['9002',0])
        self.assertEqual(x[m['before_node']]['inputs']['images'],['15',0])
        self.assertEqual(x['9002']['inputs']['denoise'],.30)
    def test_quality(self):
        p=['masterpiece'];n=[]
        image_quality.apply(p,n,{'positive':['masterpiece','best quality'],'negative':['lowres']})
        self.assertEqual(p,['masterpiece','best quality']);self.assertEqual(n,['lowres'])
