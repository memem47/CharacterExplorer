import ast
import unittest
from pathlib import Path
SOURCE=Path(__file__).resolve().parents[1]/'src'/'explorer_gui.py'
class CloseTests(unittest.TestCase):
    def test_close_no_confirmation(self):
        tree=ast.parse(SOURCE.read_text(encoding='utf-8'))
        gui=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='gui')
        close=next(n for n in gui.body if isinstance(n,ast.FunctionDef) and n.name=='close')
        calls=[ast.unparse(n.func) for n in ast.walk(close) if isinstance(n,ast.Call)]
        self.assertIn('stop_event.set',calls)
        self.assertIn('win.destroy',calls)
        self.assertFalse(any('messagebox' in c for c in calls))
    def test_workers_non_daemon(self):
        tree=ast.parse(SOURCE.read_text(encoding='utf-8'))
        threads=[n for n in ast.walk(tree) if isinstance(n,ast.Call) and ast.unparse(n.func)=='threading.Thread']
        self.assertEqual(len(threads),2)
        for n in threads:
            self.assertIs(next(k.value.value for k in n.keywords if k.arg=='daemon'),False)
