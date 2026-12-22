import unittest
from pathlib import Path
class LayoutTests(unittest.TestCase):
    def test_footer_reserved_before_notebook(self):
        s=(Path(__file__).resolve().parents[1]/'src/explorer_gui.py').read_text(encoding='utf-8')
        self.assertLess(s.index("footer.pack(side='bottom'"),s.index("book.pack("))
        self.assertIn("gene_canvas.create_window",s)
        for label in ('ランダム生成','進化探索','生成再開','途中終了','設定を保存'):
            self.assertIn(label,s)
        compile(s,'explorer_gui.py','exec')
