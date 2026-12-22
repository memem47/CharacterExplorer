import ast
import unittest
from pathlib import Path
class TabLayoutTests(unittest.TestCase):
    def test_groups(self):
        source=(Path(__file__).resolve().parents[1]/'src'/'explorer_gui.py').read_text(encoding='utf-8')
        tree=ast.parse(source)
        gui=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='gui')
        assignments={n.targets[0].id:n.value for n in gui.body if isinstance(n,ast.Assign) and isinstance(n.targets[0],ast.Name)}
        self.assertEqual(ast.literal_eval(assignments['clothing_keys']),('color','material','outfit','injury'))
        self.assertIn("tabs['assets']",ast.unparse(assignments['asset_body']))
        self.assertIn("render_settings, ('render_style',)",ast.unparse(assignments['gene_groups']))
        self.assertIn("asset_settings",ast.unparse(assignments['asset_panel']))
        self.assertIn("for k,(box,keys) in choices.items()",source)
