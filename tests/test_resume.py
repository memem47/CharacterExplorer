import sys,tempfile,unittest,threading
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import engine,resume
class ResumeTests(unittest.TestCase):
    def test_resume_keeps_completed(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);folder=root/'experiments'/'test';folder.mkdir(parents=True)
            engine.save_json(folder/'experiment.json',{'config':{'count':3,'server':'http://localhost','timeout_seconds':5},'planning_complete':True})
            for i in range(1,4):
                m=dict(image=f'{i:04d}.png',status='completed' if i==1 else 'cancelled',seed=i,cfg=5,steps=28,api_workflow={'seed':i},variant_label='test',rating=5 if i==1 else None)
                engine.save_json(folder/f'{i:04d}.json',m)
            (folder/'0001.png').write_bytes(b'original')
            calls=[]
            def request(server,path,data=None,binary=False):
                if path=='/prompt':calls.append(data['prompt']['seed']);return {'prompt_id':'p'}
                if path=='/history/p':return {'p':{'outputs':{'16':{'images':[{'filename':'x.png','subfolder':'','type':'output'}]}}}}
                if path.startswith('/view?'):return b'\x89PNG\r\n\x1a\n'
                return {}
            with patch.object(engine,'request',side_effect=request):_,plans=resume.run(folder,root=root)
            self.assertEqual(calls,[2,3]);self.assertEqual((folder/'0001.png').read_bytes(),b'original')
            self.assertEqual(engine.load_json(folder/'0001.json')['rating'],5)
            self.assertEqual(len((folder/'results.csv').read_text(encoding='utf-8-sig').splitlines()),4)
            self.assertTrue(all(m['status']=='completed' for m in plans))
    def test_incomplete_plan_rejected(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);folder=root/'experiments'/'test';folder.mkdir(parents=True)
            engine.save_json(folder/'experiment.json',{'config':{'count':2},'planning_complete':False})
            with self.assertRaises(ValueError):resume.inspect(folder,root)

    def test_delete_after_resume_inspection(self):
        import image_delete
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);folder=root/'experiments'/'test';folder.mkdir(parents=True)
            engine.save_json(folder/'experiment.json',{'config':{'count':2,'server':'http://localhost','timeout_seconds':5},'planning_complete':True})
            for i in (1,2):
                engine.save_json(folder/f'{i:04d}.json',dict(image=f'{i:04d}.png',status='completed' if i==1 else 'cancelled',seed=i,cfg=5,steps=28,api_workflow={'seed':i},variant_label='test'))
            (folder/'0001.png').write_bytes(b'original')
            inspect=resume.inspect
            def inspect_then_delete(*args):
                result=inspect(*args)
                image_delete.delete_pair(folder/'0001.json',root)
                return result
            calls=[]
            def request(server,path,data=None,binary=False):
                if path=='/prompt':calls.append(data['prompt']['seed']);return {'prompt_id':'p'}
                if path=='/history/p':return {'p':{'outputs':{'16':{'images':[{'filename':'x.png','subfolder':'','type':'output'}]}}}}
                if path.startswith('/view?'):return b'\x89PNG\r\n\x1a\n'
                return {}
            with patch.object(resume,'inspect',side_effect=inspect_then_delete),patch.object(engine,'request',side_effect=request):
                resume.run(folder,root=root)
            self.assertEqual(calls,[2])
            self.assertFalse((folder/'0001.json').exists());self.assertFalse((folder/'0001.png').exists())
            self.assertTrue((folder/'0002.png').is_file())
