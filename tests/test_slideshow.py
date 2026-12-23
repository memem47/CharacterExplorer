import unittest,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from slideshow import next_index
from gallery_model import filter_items
class SlideTests(unittest.TestCase):
    def test_wrap(self):
        self.assertEqual(next_index(2,3),0)
        self.assertEqual(next_index(0,3,-1),2)
        self.assertEqual(next_index(0,0),0)
    def test_discard(self):
        a=(Path('a'),{'discard_candidate':True})
        b=(Path('b'),{})
        self.assertEqual(filter_items([a,b],rating='discard'),[a])
