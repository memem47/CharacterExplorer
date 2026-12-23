import unittest,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from style_compare import geometry,point_at,center_for_point,clamp_center
class CompareTests(unittest.TestCase):
    def test_fit(self):
        self.assertEqual(geometry((640,768),(640,768),100,(.5,.5)),(0,0,640,768))
    def test_cursor_anchor(self):
        size=(640,768);vp=(640,768);p=(220,300)
        uv=point_at(size,vp,100,(.5,.5),p)
        c=center_for_point(size,vp,400,p,uv)
        actual=point_at(size,vp,400,c,p)
        for a,b in zip(actual,uv):self.assertAlmostEqual(a,b)
    def test_pan_clamp(self):
        self.assertEqual(clamp_center((100,100),(100,100),200,(-1,2)),(.25,.75))
    def test_high_zoom(self):
        self.assertEqual(geometry((640,768),(640,768),3200,(.5,.5))[2:],(20480,24576))
