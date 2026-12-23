import sys,unittest,json,tempfile
from pathlib import Path
REPO=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(REPO/'src'))
import settings
class SafetyTests(unittest.TestCase):
    def test_local_merge(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/'prompts';p.mkdir()
            path=p/'safety.json'
            path.write_text(json.dumps({'negative_add':['watermark'],'optional_tags':{}}),encoding='utf-8')
            before=path.read_bytes()
            standard=settings.read(REPO/'defaults/prompts/safety.json')
            rule=settings.prompt_definition(Path(t),'safety')
            self.assertEqual(rule['positive_add'],standard['positive_add'])
            self.assertEqual(rule['negative_add'],list(dict.fromkeys([*standard['negative_add'],'watermark'])))
            self.assertNotIn('optional_tags',rule)
            self.assertEqual(path.read_bytes(),before)
    def test_dedup(self):
        standard=settings.read(REPO/'defaults/prompts/safety.json')
        self.assertEqual(settings.safety_definition(standard,standard),standard)
    def test_no_local(self):
        with tempfile.TemporaryDirectory() as t:
            self.assertEqual(settings.prompt_definition(Path(t),'safety'),settings.read(REPO/'defaults/prompts/safety.json'))
    def test_invalid_list(self):
        standard=settings.read(REPO/'defaults/prompts/safety.json')
        with self.assertRaises(ValueError):settings.safety_definition(standard,{'negative_add':'invalid'})
    def test_changed(self):
        self.assertEqual(settings.changed_prompts({'a':{},'b':{'x':1}},{'a':{},'b':{}}),{'b':{'x':1}})
