import sys,tempfile,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import image_store as store
import engine,resume
class StoreTests(unittest.TestCase):
    def test_recursive_and_unique_paths(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            for folder in (root/'images'/'nested',root/'profiles'/'old',root/'experiments'/'old'):
                folder.mkdir(parents=True)
                (folder/'0001.png').touch()
                engine.save_json(folder/'0001.json',{'image':'0001.png','status':'completed'})
            rows=store.catalog(root)
            self.assertEqual(len(rows),3)
            self.assertEqual(len({p for p,m in rows}),3)
            self.assertTrue(all(p.is_absolute() for p,m in rows))
    def test_names_and_resume(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);folder=store.directory(root)
            run=store.run_id();names=store.names(folder,run,2)
            self.assertNotEqual(run,store.run_id())
            for n in names:engine.save_json(folder/(n+'.json'),{'image':n+'.png','status':'planned','run_id':run})
            engine.save_json(folder/'runs'/(run+'.json'),{'slots':names,'planning_complete':True,'config':{}})
            self.assertEqual(len(resume.inspect(folder,root)[2]),2)
            with self.assertRaises(FileExistsError):store.names(folder,run,2)
