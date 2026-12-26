import sys,unittest,tempfile,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import temp_cleanup as tc
class CleanupTests(unittest.TestCase):
    def test_cleanup(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/'temp';root.mkdir()
            source=root/'preview.png';other=root/'other.png'
            dest=Path(d)/'saved.png';record=dest.with_suffix('.json')
            data=b'\x89PNG\r\n\x1a\n' + b'test image';source.write_bytes(data);dest.write_bytes(data);other.write_bytes(data)
            m={'status':'completed','prompt_id':'id','server_image':{'type':'temp','filename':'preview.png','subfolder':''},'api_workflow':{'16':{'class_type':'PreviewImage'}},'temp_cleanup':{'enabled':True,'directory':str(root)}}
            record.write_text(json.dumps(m))
            self.assertEqual(tc.cleanup('http://localhost:8188',m,dest,record,data),'deleted')
            self.assertTrue(dest.exists());self.assertTrue(other.exists())
            source.write_bytes(b'other image')
            self.assertEqual(tc.cleanup('http://localhost:8188',m,dest,record,data),'content_mismatch')
            self.assertTrue(source.exists())
            self.assertEqual(tc.cleanup('http://remote:8188',m,dest,record,data),'remote_server')
            m['server_image']['filename']='../saved.png'
            self.assertEqual(tc.cleanup('http://localhost:8188',m,dest,record,data),'unsupported_path')

    def test_detect(self):
        with tempfile.TemporaryDirectory() as d:
            base=Path(d);root=base/'CharacterExplorer'/'local';root.mkdir(parents=True)
            comfy=base/'ComfyUI';comfy.mkdir();(comfy/'main.py').touch();(comfy/'temp').mkdir()
            self.assertEqual(tc.detect(root),str(comfy/'temp'))
            c={'server':'http://localhost:8188','delete_comfy_temp':True,'comfy_temp_dir':''}
            self.assertEqual(tc.resolved(c,root)['comfy_temp_dir'],str(comfy/'temp'))
            c['comfy_temp_dir']='explicit';self.assertEqual(tc.resolved(c,root)['comfy_temp_dir'],'explicit')
