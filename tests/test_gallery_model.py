import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import gallery_model as gm
class GalleryTests(unittest.TestCase):
    def setUp(self):
        self.items=[(Path(f'run/{i:04}.json'),dict(rating=i%6 or None,asset_type='character' if i%2 else 'sword',art_style='normal' if i%3 else 'pixel')) for i in range(1000)]
    def test_unrated(self):
        a=gm.filter_items(self.items,'unrated')
        self.assertEqual(len(a),167)
        self.assertTrue(all(m['rating'] is None for _,m in a))
    def test_combined(self):
        a=gm.filter_items(self.items,'4+','sword','normal')
        self.assertTrue(a)
        self.assertTrue(all(m['rating'] in (4,5) and m['asset_type']=='sword' and m['art_style']=='normal' for _,m in a))
    def test_pages(self):
        a,p,n=gm.page_slice(self.items,99,24)
        self.assertEqual((len(a),p,n),(16,41,42))
        self.assertEqual(gm.page_slice([],3),( [],0,1))
    def test_rating_order(self):
        a=gm.filter_items(self.items,order='rating')
        self.assertEqual(a[0][1]['rating'],5)
