import unittest,sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import explorer as ex
class ProfileCatalogTests(unittest.TestCase):
    def test_same_filename(self):
        with tempfile.TemporaryDirectory() as t:
            a=Path(t)/'a';b=Path(t)/'b'
            for p in (a,b):
                p.mkdir()
                (p/'0001.png').touch()
                ex.old.save_json(p/'0001.json',{'image':'0001.png','status':'completed'})
            self.assertEqual([p for p,m in ex.catalog(a)],[a/'0001.json'])
            self.assertEqual([p for p,m in ex.catalog(b)],[b/'0001.json'])
