import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import quality,framing
class PortraitTests(unittest.TestCase):
    def test_preset(self):
        c={'quality':'portrait_preview','steps':[28]}
        w={'11':{'inputs':{'width':832,'height':1216}},'14':{'inputs':{'steps':28}}}
        cc,ww=quality.effective(c,w)
        self.assertEqual(cc['steps'],[12])
        self.assertEqual(ww['11']['inputs'],{'width':512,'height':512})
        self.assertEqual(w['11']['inputs']['height'],1216)
        self.assertEqual(c['steps'],[28])
    def test_framing(self):
        p,n=framing.portrait('full body, full character illustration, opaque clothing, adult character','close-up, cut off feet, nude, graphic injury')
        self.assertNotIn('full body',p.split(', '))
        self.assertIn('bust shot',p)
        self.assertIn('adult character',p)
        self.assertIn('nude',n)
        self.assertNotIn('close-up',n.split(', '))
    def test_asset_rejected(self):
        with self.assertRaises(ValueError):quality.effective({'quality':'portrait_preview','asset_type':'sword'}, {})
