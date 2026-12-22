import sys,unittest,copy
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import pose_genes as pg
import bands
class MotionTests(unittest.TestCase):
    def test_default_definitions(self):
        lib=pg.definition()
        self.assertEqual(len(lib['dynamic']),6)
        for axis in ('dynamic','symmetry'):
            self.assertTrue(all('min' not in b and 'max' not in b for b in lib[axis]))
            bands.validate(lib[axis])
        self.assertEqual(bands.chosen({'mode':'fixed','value':'表現豊か'},lib['dynamic']),['軽い動作'])
    def test_seated_and_jump(self):
        g={k:v['value'] for k,v in pg.PRESETS['標準素体'].items()}
        g['pose_legs']='seated';p=[];n=[];pg.apply(g,p,n)
        self.assertIn('motionless posture',p)
        self.assertNotIn('expressive full-body pose',p)
        g['pose_legs']='jump';before=copy.deepcopy(g);p=[];n=[];pg.apply(g,p,n)
        self.assertNotIn('motionless posture',p)
        self.assertIn('dynamic body movement',p)
        self.assertEqual(g,before)
        self.assertGreaterEqual(pg.effective(g)['pose_dynamic'],61)
    def test_legacy_nonstanding(self):
        lib=copy.deepcopy(pg.definition())
        lib['dynamic']=[dict(name='old',min=0,max=100,positive_add=['neutral standing pose'])]
        g={k:v['value'] for k,v in pg.PRESETS['標準素体'].items()}
        g['pose_legs']='seated';p=[];n=[];pg.apply(g,p,n,lib=lib)
        self.assertIn('expressive full-body pose',p)
        self.assertNotIn('neutral standing pose',p)
