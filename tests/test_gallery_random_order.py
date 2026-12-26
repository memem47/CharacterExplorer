import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from gallery_model import filter_items

class RandomOrderTests(unittest.TestCase):
    def test_stable_under_rating_and_refresh(self):
        rows=[(Path(f'{i}.json'),{'rating':None}) for i in range(30)]
        order=lambda items,seed=17: [p for p,m in filter_items(items,order='random',random_seed=seed)]
        initial=order(rows)
        rows[0][1]['rating']=5
        self.assertEqual(initial,order(list(reversed(rows))))
        self.assertEqual(len(set(initial)),30)
        self.assertNotEqual(initial,order(rows,18))
        self.assertEqual([p for p in initial if p!=rows[0][0]],[p for p,m in filter_items(rows,rating='unrated',order='random',random_seed=17)])
