import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from review_picker import range_indices,apply_indices,rectangle_indices

class PickerTests(unittest.TestCase):
    def test_range(self):
        self.assertEqual(list(range_indices(5,2)),[2,3,4,5])
        self.assertEqual(apply_indices({0},list(range(8)),range_indices(2,5),True),{0,2,3,4,5})
    def test_remove(self):
        self.assertEqual(apply_indices({0,1,2},list(range(3)),[-1,1,9],False),{0,2})
    def test_rectangle(self):
        self.assertEqual(rectangle_indices((2,1),(1,0),6,24),[1,2,7,8])
        self.assertEqual(rectangle_indices((1,0),(2,1),6,8),[1,2,7])
