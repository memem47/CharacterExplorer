import io,json,sys,tempfile,unittest,zipfile
from pathlib import Path
from unittest.mock import patch
from PIL import Image
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import lora_ai_export as ae
import private_png

class AIExportTest(unittest.TestCase):
    def test_archive_and_private_map(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);folder=root/'images';folder.mkdir()
            record=folder/'private.json';record.write_text('{}')
            raw=io.BytesIO();Image.new('RGB',(1400,700),'blue').save(raw,format='PNG')
            (folder/'private.png').write_bytes(private_png.pack(raw.getvalue()))
            meta={'image':'private.png','genes':{'training_case':'face_front','training_caption':'private text'},'positive_prompt':'secret'}
            with patch.object(ae.ds,'candidates',return_value=[(record,meta)]):
                path=ae.export('Private Name',root)
            with zipfile.ZipFile(path) as z:
                self.assertIsNone(z.testzip())
                m=json.loads(z.read('manifest.json'))
                self.assertEqual(m['count'],1)
                self.assertNotIn('Private Name',str(m))
                self.assertNotIn('private text',str(m))
                self.assertNotIn('local_mapping.json',z.namelist())
                with Image.open(io.BytesIO(z.read('images/I00001.jpg'))) as im:
                    self.assertEqual(im.size,(1024,512))
                self.assertIn('contact_sheets/sheet_001.jpg',z.namelist())
            local=json.loads((path.parent/'local_mapping.json').read_text())
            self.assertEqual(local['images']['I00001']['record'],'images/private.json')
            self.assertEqual(local['export_id'],m['export_id'])
    def test_empty(self):
        with tempfile.TemporaryDirectory() as tmp:
            with patch.object(ae.ds,'candidates',return_value=[]):
                with self.assertRaises(ValueError):ae.export('Test',Path(tmp))
