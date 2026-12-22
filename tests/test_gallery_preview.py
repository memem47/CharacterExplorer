import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from gallery_preview import fit_size
class PreviewTests(unittest.TestCase):
    def test_fit(self):
        self.assertEqual(fit_size((800,1200),(200,300)),(200,300))
        self.assertEqual(fit_size((800,1200),(200,300),2),(400,600))
    def test_integer_pixel(self):
        self.assertEqual(fit_size((64,96),(200,300),1,True),(192,288))
    def test_limit(self):
        self.assertLessEqual(max(fit_size((1000,2000),(4000,4000),4)),4096)
