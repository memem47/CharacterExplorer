import sys,tempfile,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import image_review as ir
import engine
class ReviewTests(unittest.TestCase):
    def test_recursive(self):
        with tempfile.TemporaryDirectory() as t:
            r=Path(t);(r/'a'/'b').mkdir(parents=True);(r/'.git').mkdir()
            for p in (r/'a'/'b'/'x.PNG',r/'y.jpg',r/'.git'/'skip.png'):p.touch()
            self.assertEqual(set(ir.scan(r)),{r/'a'/'b'/'x.PNG',r/'y.jpg'})
    def test_fit(self):
        self.assertEqual(ir.fit_size((800,1200),(1000,600)),(400,600))
        self.assertEqual(ir.fit_size((800,1200),(1000,600),True),(800,1200))
    def test_metadata(self):
        with tempfile.TemporaryDirectory() as t:
            r=Path(t);p=r/'a.png';p.touch()
            self.assertIsNone(ir.metadata(p)[0])
            engine.save_json(r/'a.json',{'image':'a.png','status':'completed','genes':{'haircolor':'blue'}})
            ir.update_review(p,{'rating':5},r)
            self.assertEqual(ir.metadata(p)[1]['rating'],5)
            self.assertEqual(ir.metadata(p)[1]['genes']['haircolor'],'blue')

    def test_shuffle(self):
        import random
        images=list(range(20))
        order=ir.shuffled_order(images,first=7,rng=random.Random(42))
        self.assertEqual(order[0],7)
        self.assertCountEqual(order,images)
        next_order=ir.shuffled_order(images,avoid_first=order[-1],rng=random.Random(43))
        self.assertCountEqual(next_order,images)
        self.assertNotEqual(next_order[0],order[-1])
        self.assertEqual(ir.shuffled_order([1],avoid_first=1),[1])
        self.assertEqual(ir.shuffled_order([]),[])
