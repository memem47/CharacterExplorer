import sys,unittest,io
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import scene_openpose as op
from PIL import Image

class OpenPoseTest(unittest.TestCase):
    def test_maps(self):
        d=op.definition()
        self.assertEqual(len(d['poses']),4)
        self.assertEqual(len(op.study_spec()['cases']),4)
        for points in d['poses'].values():
            data=op.render(points)
            with Image.open(io.BytesIO(data)) as im:
                self.assertEqual(im.size,(1024,1536))
                self.assertIsNotNone(im.getbbox())
    def test_workflow(self):
        w={'14':{'inputs':{'positive':['3',0],'negative':['4',0],'seed':42}},'17':{}}
        d=op.definition()
        self.assertEqual(op.apply(w,d['conditions'][0],d,'map.png'),w)
        for c in d['conditions'][1:]:
            out=op.apply(w,c,d,'map.png')
            k=out['14']['inputs']['positive'][0]
            self.assertEqual(out[k]['inputs']['strength'],c['strength'])
            self.assertEqual(out[k]['inputs']['positive'],['3',0])
            self.assertEqual(out['14']['inputs']['seed'],42)
            self.assertEqual(w['14']['inputs']['positive'],['3',0])
