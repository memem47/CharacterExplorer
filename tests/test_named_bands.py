import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import bands
class BandsTests(unittest.TestCase):
    def test_named_and_legacy(self):
        b=[dict(name='a',min=0,max=25),dict(name='b',min=26,max=50),dict(name='c',min=51,max=75),dict(name='d',min=76,max=100)]
        bands.validate(b)
        self.assertEqual(bands.domains({'mode':'random','candidates':['a','d']},b),[12,88])
        self.assertEqual(bands.domains({'mode':'random','min':20,'max':30},b),[12,38])
        self.assertEqual(bands.domains({'mode':'fixed','value':42},b),[42])
        self.assertEqual(bands.domains({'mode':'fixed','value':'c'},b,60,60),[60])
    def test_invalid(self):
        with self.assertRaises(ValueError):bands.validate([dict(name='a',min=0,max=99)])
