import unittest,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from style_compare import LinkedViews
class FakePane:
    def set_view(self,zoom,center):
        self.zoom=zoom;self.center=center
class LinkedTests(unittest.TestCase):
    def test_all_and_late(self):
        v=LinkedViews();a,b,c=FakePane(),FakePane(),FakePane()
        v.add(a);v.add(b);a.set_view(400,(.4,.6));v.changed(a);v.add(c)
        for p in (a,b,c):self.assertEqual((p.zoom,p.center),(400,(.4,.6)))
    def test_refresh_and_reset(self):
        v=LinkedViews();v.set_view(800,(.3,.7));v.clear();p=FakePane();v.add(p)
        self.assertEqual(p.zoom,800);v.reset();self.assertEqual((p.zoom,p.center),(100,(.5,.5)))
