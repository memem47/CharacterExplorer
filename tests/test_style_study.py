import unittest,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import style_study as s
class StudyTests(unittest.TestCase):
    def test_seeds(self):
        self.assertEqual(s.seeds(12345,10),list(range(12345,12355)))
    def test_pairs(self):
        rows=[dict(seed=k,variant_label=n,image=f'{k}-{n}.png') for k in (1,2) for n in ('a','b','c')]
        pairs=s.pairs(rows)
        self.assertEqual(len(pairs),6)
        for a,b in pairs:self.assertEqual(a[0],b[0]);self.assertNotEqual(a,b)
