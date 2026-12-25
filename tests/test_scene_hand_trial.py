import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import scene_hand_trial as t
import structure_review as sr
class HandTests(unittest.TestCase):
    def test_variants(self):
        g={'a':'adult knight, red hair','b':'adult knight, blue hair'}
        p='character A: '+g['a']+', character B: '+g['b']
        n='bad hands, gore'
        out={k:t.variant(k,p,n,g) for k in t.LABELS}
        self.assertEqual(out['AB'],(p,n))
        self.assertIn('well-drawn hands',out['AC'][0])
        self.assertIn('fingers wrapped around the hilt',out['AD'][0])
        self.assertEqual(out['AE'][0],p)
        self.assertEqual(out['AF'][1].count('bad hands'),1)
        self.assertEqual(out['AG'][0].count('firmly holding their own sword'),2)
        self.assertTrue(all('gore' in v[1] for v in out.values()))
    def test_unknown(self):
        rows=[{'available':True},{'available':True,'rating':4,'structure_review':dict.fromkeys(sr.ITEMS,'ok')},{'available':True,'structure_review':{'grip':'bad'}}]
        v=sr.summary(rows)
        self.assertEqual(v['structure']['ok'],1)
        self.assertEqual(v['structure']['bad'],1)
        self.assertEqual(v['structure']['unknown'],1)
        self.assertEqual(v['structure']['rate'],.5)

    def test_normal_scope(self):
        p,n='base prompt','base negative'
        g={'shot_mode':'third','interaction':'剣戟','camera_distance':'腰上'}
        self.assertEqual(t.normal(p,n,g),t.variant('AD',p,n,g))
        self.assertEqual(t.normal(*t.normal(p,n,g),g),t.normal(p,n,g))
        for override in ({'shot_mode':'first'},{'interaction':'会話'},{'camera_distance':'全身'},{'camera_distance':'胸上'},{'camera_distance':'膝上'},{'camera_distance':'広め全身'}):
            self.assertEqual(t.normal(p,n,dict(g,**override)),(p,n))
