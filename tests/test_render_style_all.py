import sys,unittest,random
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import explorer as ex
class AllTests(unittest.TestCase):
    def test_shared(self):
        d={'haircolor':['blue','red'],'cfg':[5,6],'steps':[20,28],'render_style':['a','b','c']}
        with patch.object(ex.details,'sample',return_value=[['face_detail','x']]) as sample:
            gs=ex.comparison_genes(d,['a','b','c'],random.Random(12),{}, {})
        self.assertEqual(sample.call_count,1)
        self.assertEqual([g['render_style'] for g in gs],['a','b','c'])
        self.assertEqual([{k:v for k,v in g.items() if k!='render_style'} for g in gs],[{k:v for k,v in gs[0].items() if k!='render_style'}]*3)
        gs[0]['details'].append(['x','y'])
        self.assertEqual(len(gs[1]['details']),1)
    def test_values(self):
        c={'asset_type':'character','art_style':'normal','render_style':{'mode':'all','candidates':['a','b']}}
        self.assertEqual(ex.comparison_values(c),['a','b'])
        c['art_style']='pixel'
        with self.assertRaises(ValueError):ex.comparison_values(c)

    def test_comparison_total(self):
        self.assertEqual(ex.comparison_total(100,list(range(17))),102)
        self.assertEqual(ex.comparison_total(100,list(range(10))),100)
        self.assertEqual(ex.comparison_total(1,['a','b']),2)
        self.assertEqual(ex.comparison_total(17,[]),17)
        with self.assertRaises(ValueError):ex.comparison_total(0,['a','b'])
    def test_repeated_draw(self):
        rng=random.Random(12)
        d={'haircolor':['blue','red'],'cfg':[5,6],'steps':[20,28]}
        with patch.object(ex.details,'sample',return_value=[]):
            a=ex.comparison_genes(d,['a','b'],rng,{}, {})
            b=ex.comparison_genes(d,['a','b'],rng,{}, {})
        self.assertEqual(a[0]['seed'],a[1]['seed'])
        self.assertEqual(b[0]['seed'],b[1]['seed'])
        self.assertNotEqual(a[0]['seed'],b[0]['seed'])
