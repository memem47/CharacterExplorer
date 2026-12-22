import sys, tempfile, unittest, json
from pathlib import Path
REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO/'src'))
from settings import merge, resolve, prompt_definition, differences

class SettingsTests(unittest.TestCase):
    def test_atomic_selector_and_lists(self):
        d = {'gene':{'mode':'random','candidates':['a']},'steps':[28],'nested':{'a':1,'b':2}}
        l = {'gene':{'mode':'fixed','value':'b'},'steps':[16],'nested':{'a':9}}
        self.assertEqual(merge(d,l),{'gene':l['gene'],'steps':[16],'nested':{'a':9,'b':2}})
        self.assertEqual(d['steps'],[28])
    def test_missing_defaults_and_local_unchanged(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp); raw='{"count":7}'
            (p/'config.json').write_text(raw)
            c=resolve(p)
            self.assertEqual(c['count'],7)
            self.assertIn('quality',c)
            self.assertEqual((p/'config.json').read_text(),raw)
            self.assertEqual(prompt_definition(p,'base'),json.loads((REPO/'defaults/prompts/base.json').read_text()))
            (p/'prompts').mkdir()
            (p/'prompts/base.json').write_text('{"positive":["local"],"negative":[]}')
            self.assertEqual(prompt_definition(p,'base')['positive'],['local'])
    def test_diff(self):
        self.assertEqual(differences({'x':1},{'x':2,'y':3}),[('x','changed'),('y','local-only')])

    def test_invalid_json_reports_path(self):
        from settings import read
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'broken.json';p.write_text('[1,\n  ]',encoding='utf-8')
            with self.assertRaises(ValueError) as ctx:read(p)
            self.assertIn(str(p.resolve()),str(ctx.exception))
            self.assertIn('line 2, column 3',str(ctx.exception))
