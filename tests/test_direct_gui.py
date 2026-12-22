"""Static regression guard against reintroducing implicit quick overrides."""
import ast
import unittest
from pathlib import Path
class DirectGuiTests(unittest.TestCase):
    def test_direct_collection(self):
        source=(Path(__file__).resolve().parents[1]/'src/explorer_gui.py').read_text(encoding='utf-8')
        tree=ast.parse(source)
        collect=next(n for n in ast.walk(tree) if isinstance(n,ast.FunctionDef) and n.name=='collect')
        text=ast.unparse(collect)
        for name in ('pose_panel.get()', 'anatomy_panel.get()', 'get_actions()', 'asset_panel.get('):
            self.assertIn(name,text)
        self.assertNotIn('quick_panel',source)
        self.assertNotIn('book.hide(',source)
        self.assertNotIn('かんたん設定',source)
