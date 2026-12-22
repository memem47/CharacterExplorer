import sys,unittest,random
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import pose_genes as pg
class DynamicPoseTests(unittest.TestCase):
    def test_presets_and_legacy(self):
        for name,axes in pg.PRESETS.items():
            d=pg.domains({'pose_control':{'mode':'advanced','axes':axes}})
            self.assertEqual(set(d),set(pg.AXES))
        self.assertEqual(pg.domains({'pose_control':pg.defaults()}),{})
    def test_random(self):
        d=pg.domains({'pose_control':{'mode':'advanced','axes':pg.PRESETS['ダイナミック・ランダム']}})
        rng=random.Random(123)
        for _ in range(500):
            g={k:rng.choice(v) for k,v in d.items()};before=g.copy()
            e=pg.effective(g);p=[];n=['nude','crouching']
            pg.apply(g,p,n)
            self.assertEqual(g,before)
            self.assertIn('nude',n)
            if e['pose_legs'] in pg.AIRBORNE:self.assertEqual(e['pose_weight'],'airborne')
            if e['pose_legs'] in pg.NONSTANDING:self.assertFalse(any('standing pose' in x for x in p))
    def test_counts(self):
        self.assertEqual([len(pg.OPTIONS[k]) for k in pg.OPTIONS],[15,13,30,28,9,11])
    def test_absent_parts(self):
        g={k:v['value'] for k,v in pg.PRESETS['標準素体'].items()}
        a={'arms':0,'legs':0,'head':'absent','neck':'absent'}
        p=[];n=[];pg.apply(g,p,n,a)
        self.assertNotIn(pg.OPTIONS['pose_arms'][g['pose_arms']],p)
        self.assertNotIn(pg.OPTIONS['pose_legs'][g['pose_legs']],p)
        self.assertNotIn('both hands visible',p)
