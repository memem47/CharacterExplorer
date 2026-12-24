import sys,tempfile,unittest,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import image_delete
import resume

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
            self.assertEqual(image_delete.delete_pair(p,root),[])
            self.assertFalse(p.exists());self.assertFalse(im.exists())
            _,manifest,plans,done=resume.inspect(folder,root)
            self.assertEqual(manifest['deleted_slots'],['a'])
            self.assertEqual([m['image'] for m in plans],['b.png'])
            self.assertEqual(done,0)
    def test_legacy_pending_batch(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);folder=root/'experiments'/'test';folder.mkdir(parents=True)
            p=folder/'0001.json';im=folder/'0001.png'
            p.write_text(json.dumps({'image':'0001.png','status':'completed','api_workflow':{}}));im.write_bytes(b'png')
            (folder/'0002.json').write_text(json.dumps({'image':'0002.png','status':'planned','api_workflow':{}}))
            (folder/'experiment.json').write_text(json.dumps({'planning_complete':True,'requested_count':2,'config':{}}))
            image_delete.delete_pair(p,root)
            _,manifest,plans,done=resume.inspect(folder,root)
            self.assertEqual(manifest['deleted_slots'],['0001'])
            self.assertEqual([m['image'] for m in plans],['0002.png'])
            self.assertEqual(done,0)

    def test_delete_while_generation_locked(self):
        import engine
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);folder=root/'images';folder.mkdir()
            p=folder/'a.json';im=folder/'a.png';before=folder/'a.before.png'
            p.write_text(json.dumps({'image':'a.png','status':'completed','face_before':before.name}));im.write_bytes(b'png');before.write_bytes(b'png')
            with engine.run_lock(folder):
                self.assertEqual(image_delete.delete_pair(p,root),[])
                self.assertTrue((folder/'.generation.lock').exists())
            self.assertFalse(im.exists());self.assertFalse(p.exists());self.assertFalse(before.exists())
