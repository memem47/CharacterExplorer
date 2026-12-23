import sys,unittest,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import bands,anatomy,details
class MechanicalTests(unittest.TestCase):
    def setUp(self):
        self.standard=json.loads((Path(__file__).resolve().parents[1]/'defaults/prompts/mechanical.json').read_text(encoding='utf-8'))
    def test_levels(self):
        bands.validate(self.standard,0)
        self.assertEqual([bands.name(bands.find(self.standard,v,0)) for v in (0,1,5,6,34,67)],['なし','極小機械化','極小機械化','軽度機械化','部分機械化','高度機械化'])
    def test_old_named(self):
        old=self.standard[2:]
        new=bands.upgrade_mechanical(old,self.standard)
        self.assertEqual(new,self.standard)
        self.assertEqual(bands.chosen({'mode':'fixed','value':'軽度機械化'},new,0),['軽度機械化'])
    def test_explicit_old(self):
        old=[dict(b,min=l,max=h) for b,(l,h) in zip(self.standard[2:],[(1,33),(34,66),(67,100)])]
        new=bands.upgrade_mechanical(old,self.standard)
        bands.validate(new,0)
        self.assertEqual(bands.find(new,0)['name'],'なし')
    def test_priority(self):
        self.assertTrue(anatomy.skip_number('mechanical',{'form':'cyborg'}))
        self.assertFalse(details.applicable('mechanical_detail',None,{'mechanical':'極小機械化'}))
