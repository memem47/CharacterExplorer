import sys,unittest,json,tempfile
from pathlib import Path
REPO=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(REPO/'src'))
import settings
class SafetyTests(unittest.TestCase):
    def test_legacy_local(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/'prompts';p.mkdir()
            path=p/'safety.json';path.write_text(json.dumps({'negative_add':['watermark']}),encoding='utf-8')
            before=path.read_bytes()
            rule=settings.prompt_definition(Path(t),'safety')
            self.assertIn('adult character',rule['positive_add'])
            self.assertIn('graphic injury',rule['negative_add'])
            self.assertIn('watermark',rule['negative_add'])
            self.assertEqual(path.read_bytes(),before)
    def test_dedup(self):
        standard=settings.read(REPO/'defaults/prompts/safety.json')
        self.assertEqual(settings.safety_definition(standard,standard),standard)
