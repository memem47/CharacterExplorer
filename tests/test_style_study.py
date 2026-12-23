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

    def test_extend_pairs_preserves_votes_and_orientation(self):
        a,b,c=[dict(seed=1,variant_label=n,image=n+'.png') for n in ('a','b','c')]
        old=dict(pairs=[['b.png','a.png']],votes=['left'])
        updated=s.extend_pairs(old,[a,b,c])
        self.assertEqual(updated['pairs'][0],old['pairs'][0])
        self.assertEqual(updated['votes'],['left'])
        self.assertEqual(len(updated['pairs']),3)
        self.assertEqual(s.extend_pairs(updated,[a,b,c]),updated)
        self.assertEqual(len(old['pairs']),1)

    def test_merged_styles(self):
        a={'A':{'positive_add':['old']}}
        b={'A':{'positive_add':['new']},'B':{}}
        merged=s.merged_styles(a,b)
        self.assertEqual(merged['A'],a['A'])
        self.assertEqual(len(merged),3)
        self.assertEqual(s.merged_styles(merged,b),merged)
