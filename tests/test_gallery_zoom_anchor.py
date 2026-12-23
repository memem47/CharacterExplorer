import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from gallery_preview import anchor_fraction,anchor_offset
class AnchorTests(unittest.TestCase):
    def test_zoom_in(self):
        vp=(500,400);p=(120,170)
        a=anchor_fraction((500,400),vp,(0,0),p)
        o=anchor_offset((1000,800),vp,p,a)
        self.assertEqual(anchor_fraction((1000,800),vp,o,p),a)
    def test_scrolled_zoom(self):
        vp=(500,400);p=(200,150)
        a=anchor_fraction((1000,800),vp,(300,200),p)
        o=anchor_offset((2000,1600),vp,p,a)
        self.assertEqual(anchor_fraction((2000,1600),vp,o,p),a)
    def test_small_centered(self):
        self.assertEqual(anchor_fraction((200,200),(400,400),(0,0),(150,150)),(.25,.25))
        self.assertEqual(anchor_offset((200,200),(400,400),(150,150),(.25,.25)),(0,0))
    def test_edge(self):
        self.assertEqual(anchor_offset((800,800),(400,400),(0,0),(1,1)),(400,400))
