import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import clothing
class ClothingTests(unittest.TestCase):
    def test_migrate(self):
        lib={'outfit':{'legacy':{},'civilian':{},'combat':{}}}
        a=clothing.migrate({'outfit':{'mode':'fixed','value':'legacy'}},lib)
        self.assertEqual(a['clothing_mode'],'simple')
        self.assertEqual(a['outfit']['value'],'civilian')
        b=clothing.migrate({'outfit':{'mode':'random','candidates':['legacy','combat']}},lib)
        self.assertEqual(b['clothing_mode'],'detailed')
        self.assertEqual(b['outfit']['value'],'combat')
    def test_explicit(self):
        self.assertEqual(clothing.mode({'clothing_mode':'simple','outfit':{'mode':'fixed','value':'combat'}}),'simple')
