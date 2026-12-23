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
    def test_optional_and_local_metadata(self):
        standard=settings.read(REPO/'defaults/prompts/safety.json')
        required=settings.required_safety_tags()
        local={key:sorted(values) for key,values in required.items()}
        self.assertEqual(settings.validate_safety(local),local)
        key='negative_add'
        local[key].pop()
        local['optional_tags']=standard
        with self.assertRaises(ValueError):settings.validate_safety(local)
    def test_required_derived_from_json(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/'prompts';p.mkdir()
            standard=settings.read(REPO/'defaults/prompts/safety.json')
            standard['negative_add'].append('test additional constraint')
            (p/'safety.json').write_text(json.dumps(standard),encoding='utf-8')
            self.assertIn('test additional constraint',settings.required_safety_tags(Path(t))['negative_add'])
            local=settings.read(REPO/'defaults/prompts/safety.json')
            with self.assertRaises(ValueError):settings.validate_safety(local,Path(t))
            self.assertEqual(settings.validate_safety(standard,Path(t)),standard)
