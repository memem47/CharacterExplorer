import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import image_quality
class Tests(unittest.TestCase):
    def test_quality(self):
        p=['masterpiece'];n=[]
        image_quality.apply(p,n,{'positive':['masterpiece','best quality'],'negative':['lowres']})
        self.assertEqual(p,['masterpiece','best quality']);self.assertEqual(n,['lowres'])
