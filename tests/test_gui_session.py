import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import gui_session

class GuiSessionTests(unittest.TestCase):
    def test_roundtrip_and_clear(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            self.assertIsNone(gui_session.read(root))
            gui_session.save('戦闘設定',root)
            self.assertEqual(gui_session.read(root),'戦闘設定')
            gui_session.save(None,root)
            self.assertIsNone(gui_session.read(root))
            self.assertEqual(list(root.iterdir()),[root/'gui_session.json'])
    def test_invalid_session(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);p=root/'gui_session.json'
            for raw in ('{','[]','{"last_profile":42}','{"last_profile":""}'):
                p.write_text(raw,encoding='utf-8')
                self.assertIsNone(gui_session.read(root))
