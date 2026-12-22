import sys,tempfile,threading,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import engine
class StopTests(unittest.TestCase):
    def run_case(self,prestop=False):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp);event=threading.Event()
            if prestop:event.set()
            plans=[dict(image=f'{i:04}.png',status='planned',api_workflow={},seed=i,cfg=5,steps=28,variant_label='test') for i in range(3)]
            calls=[]
            def request(server,path,data=None,binary=False):
                calls.append(path)
                if path=='/prompt':return {'prompt_id':'p'}
                if path=='/history/p':
                    event.set()
                    return {'p':{'outputs':{'16':{'images':[{'filename':'x.png','subfolder':'','type':'output'}]}}}}
                if path.startswith('/view?'):return b'\x89PNG\r\n\x1a\n'
                return {}
            with patch.object(engine,'request',side_effect=request):
                result=engine.execute_plans('http://localhost',folder,plans,5,event)
            self.assertEqual(calls.count('/prompt'),0 if prestop else 1)
            self.assertEqual(len(result),0 if prestop else 1)
            self.assertEqual([m['status'] for m in plans],['cancelled']*3 if prestop else ['completed','cancelled','cancelled'])
            for m in plans:self.assertEqual(engine.load_json(folder/Path(m['image']).with_suffix('.json'))['status'],m['status'])
            self.assertNotIn('/interrupt',calls)
            if not prestop:self.assertTrue((folder/'0000.png').is_file())
    def test_stop_before_submission(self):self.run_case(True)
    def test_finish_current_image(self):self.run_case()
