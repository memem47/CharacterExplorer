import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import bands
class OptionalRangesTests(unittest.TestCase):
    def test_named(self):
        b=[{'name':x} for x in ('a','b','c','d')]
        bands.validate(b)
        self.assertEqual(bands.domains({'mode':'random','candidates':['a','d']},b,named=True),['a','d'])
        self.assertEqual(bands.find(b,'c')['name'],'c')
        self.assertNotIn('min',b[0])
    def test_endpoints(self):
        b=[{'name':x} for x in ('organic','partial','full')]
        bands.validate(b,endpoints=True)
        self.assertEqual(bands.domains({'mode':'fixed','value':'full'},b,endpoints=True),[100])
    def test_mechanical(self):
        b=[{'name':'a'},{'name':'b'}]
        bands.validate(b,1)
        self.assertEqual(bands.domains({'mode':'random','min':1,'max':100},b,minimum=1,named=True),['a','b'])
