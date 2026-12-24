import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import gallery_model as model

class PageWrapTests(unittest.TestCase):
    def test_edges(self):
        items=list(range(2358))
        self.assertEqual(model.move_page_index(items,0,-1),98)
        self.assertEqual(model.move_page_index(items,98,1),0)
        self.assertEqual(model.move_page_index(items,5,1),6)
        self.assertEqual(model.move_page_index(items,5,-1),4)
        page,idx,total=model.page_slice(items,98)
        self.assertEqual((idx,total,len(page)),(98,99,6))
    def test_small(self):
        for items in ([],[1],list(range(24))):
            for delta in (-1,1):
                self.assertEqual(model.move_page_index(items,0,delta),0)
