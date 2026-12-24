import sys,tempfile,unittest,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import image_delete

class DeleteTests(unittest.TestCase):
    def test_pair_and_preserve_other(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);folder=root/'images';folder.mkdir()
            p=folder/'a.json';im=folder/'a.png';other=folder/'b.png'
            p.write_text(json.dumps({'image':'a.png','status':'completed'}));im.write_bytes(b'png');other.write_bytes(b'other')
            self.assertEqual(image_delete.delete_pair(p,root),[])
            self.assertFalse(p.exists());self.assertFalse(im.exists());self.assertTrue(other.exists())
    def test_unfinished(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);folder=root/'images';folder.mkdir()
            p=folder/'a.json';im=folder/'a.png'
            p.write_text(json.dumps({'image':'a.png','status':'planned'}));im.write_bytes(b'png')
            with self.assertRaises(ValueError):image_delete.delete_pair(p,root)
            self.assertTrue(p.exists());self.assertTrue(im.exists())
    def test_pending_batch(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);folder=root/'images';folder.mkdir();(folder/'runs').mkdir()
            p=folder/'a.json';im=folder/'a.png'
            p.write_text(json.dumps({'image':'a.png','status':'completed','run_id':'r'}));im.write_bytes(b'png')
            (folder/'b.json').write_text(json.dumps({'image':'b.png','status':'planned','run_id':'r'}))
            (folder/'runs'/'r.json').write_text(json.dumps({'planning_complete':True,'slots':['a','b']}))
            with self.assertRaises(ValueError):image_delete.delete_pair(p,root)
            self.assertTrue(p.exists());self.assertTrue(im.exists())
