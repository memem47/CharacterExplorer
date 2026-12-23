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
