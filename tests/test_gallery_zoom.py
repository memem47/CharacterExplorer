import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from gallery_preview import fit_size,visible_region,ZOOM_LEVELS
class ZoomTests(unittest.TestCase):
    def test_levels(self):
        self.assertEqual(ZOOM_LEVELS[-1],3200)
        self.assertIn(400,ZOOM_LEVELS)
    def test_original_virtual_size(self):
        self.assertEqual(fit_size((1024,1024),(600,600),32,max_dimension=None),(19200,19200))
        self.assertEqual(fit_size((1024,1024),(600,600),32),(4096,4096))
    def test_visible(self):
        rect,uv=visible_region((19200,19200),(600,600),(9600,9600))
        self.assertEqual(rect,(9600,9600,10202,10202))
        self.assertEqual(uv[:2],(.5,.5))
    def test_centered(self):
        rect,uv=visible_region((200,100),(600,600),(0,0))
        self.assertEqual(rect,(200,250,400,350))
        self.assertEqual(uv,(0,0,1,1))
