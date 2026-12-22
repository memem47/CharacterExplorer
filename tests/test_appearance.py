import json, sys, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
REPO=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(REPO/'src'),str(REPO/'tools')]
import explorer as ex
from init_local import initialize

class AppearanceTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root=Path(t.name)
        initialize(REPO/'defaults',self.root,'test.safetensors')
        for p in [patch.object(ex,'ROOT',self.root),patch.object(ex.old,'ROOT',self.root)]:
            p.start();self.addCleanup(p.stop)
    def test_gender_range_and_fixed_colors(self):
        c,lib=ex.load()
        for n in range(101):
            self.assertEqual(sum(b['min']<=n<=b['max'] for b in lib['gender']),1)
        a=ex.parser().parse_args(['--dry-run','--count','5','--gender-low','50','--gender-high','50','--skincolors','deep','--eyecolors','green','--bodytypes','broad'])
        _,plans=ex.plan(a)
        for m in plans:
            self.assertEqual(m['genes']['gender'],50)
            self.assertIn('androgynous appearance',m['positive_prompt'])
            self.assertIn('deep brown skin',m['positive_prompt'])
            self.assertIn('green eyes',m['positive_prompt'])
            self.assertIn('broad build',m['positive_prompt'])
            self.assertIn('nude',m['negative_prompt'])
    def test_missing_keys_in_existing_local(self):
        p=self.root/'config.json';c=json.loads(p.read_text())
        for k in ('gender','skincolor','eyecolor','bodytype'):
            del c[k];(self.root/'prompts'/f'{k}.json').unlink()
        p.write_text(json.dumps(c));before=p.read_bytes()
        a=ex.parser().parse_args(['--count','2'])
        _,plans=ex.plan(a)
        self.assertTrue(all('gender' in m['genes'] for m in plans))
        self.assertEqual(before,p.read_bytes())
    def test_invalid_range(self):
        c,lib=ex.load()
        with self.assertRaises(ValueError):ex.domains(ex.parser().parse_args(['--gender-low','101']),c,lib)
