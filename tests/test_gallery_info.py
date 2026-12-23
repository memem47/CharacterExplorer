import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from gallery_model import info_lines
class GalleryInfoTests(unittest.TestCase):
    def test_recorded_values(self):
        lines=info_lines(Path('folder/0001.json'),{'image':'0001.png','profile_name':'test','genes':{'haircolor':'blue','hairstyle':'long','muscle':'標準','pose_custom':'x','cfg':5}})
        for x in ('test/0001.png','髪色: blue','髪型: long','筋肉量: 標準','pose_custom: x','CFG: 5'):self.assertIn(x,lines)
    def test_legacy(self):
        lines=info_lines(Path('old/0001.json'),{'variant_label':'a | b'})
        self.assertIn('a',lines);self.assertIn('b',lines)
