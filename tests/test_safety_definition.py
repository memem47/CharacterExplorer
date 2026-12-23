import sys,unittest,json,tempfile
from pathlib import Path
REPO=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(REPO/'src'))
import settings
class SafetyTests(unittest.TestCase):
    def test_replacement(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/'prompts';p.mkdir()
            rule={'negative_add':['watermark']}
            path=p/'safety.json';path.write_text(json.dumps(rule),encoding='utf-8')
            self.assertEqual(settings.prompt_definition(Path(t),'safety'),rule)
            with self.assertRaises(ValueError):settings.validate_safety(rule)
    def test_standard(self):
        standard=settings.read(REPO/'defaults/prompts/safety.json')
        self.assertEqual(settings.validate_safety(standard),standard)
    def test_changed(self):
        self.assertEqual(settings.changed_prompts({'a':{},'b':{'x':1}},{'a':{},'b':{}}),{'b':{'x':1}})
