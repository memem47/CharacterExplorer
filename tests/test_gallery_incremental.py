import sys
import unittest
from pathlib import Path
from unittest.mock import Mock
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import gallery_model
import gallery_gui

class IncrementalGalleryTests(unittest.TestCase):
    def test_cached_sort_does_not_stat_files(self):
        a,b=Path('missing/a.json'),Path('missing/b.json')
        rows=[(a,{'image':'a.png'}),(b,{'image':'b.png'})]
        self.assertEqual(gallery_model.filter_items(rows,stamps={a:1,b:2}),rows[::-1])
    def test_saved_event_does_not_scan_or_render(self):
        g=gallery_gui.Gallery.__new__(gallery_gui.Gallery)
        g.folder=None;g.records={};g.stamps={};g.scan_busy=True;g.scan_changes={};g.dirty=False
        g.catalog=Mock(side_effect=AssertionError('scan'));g.render=Mock()
        p=Path('a.json');m={'image':'a.png','status':'completed'}
        from unittest.mock import patch
        with patch.object(Path,'is_file',return_value=True):g.add_saved(p,m,42)
        self.assertEqual(g.records,{p:m})
        self.assertEqual(g.scan_changes,{p:(m,42)})
        self.assertTrue(g.dirty)
        g.render.assert_not_called()

    def test_hidden_update_does_not_render(self):
        import queue
        g=gallery_gui.Gallery.__new__(gallery_gui.Gallery)
        g.scan_results=queue.Queue();g.dirty=True;g.render=Mock()
        g.flush_updates(False)
        self.assertTrue(g.dirty)
        g.render.assert_not_called()

    def test_delete_from_thumbnail_and_original(self):
        from types import SimpleNamespace
        g=gallery_gui.Gallery.__new__(gallery_gui.Gallery)
        g.delete_held=False;g.delete_selected=Mock()
        event=SimpleNamespace(keysym='Delete')
        self.assertEqual(g.key(event),'break')
        g.delete_selected.assert_called_once_with()
        self.assertEqual(g.original_key(event),'break')
        g.delete_selected.assert_called_once_with()
        g.release_delete()
        self.assertEqual(g.original_key(event),'break')
        self.assertEqual(g.delete_selected.call_count,2)
        g.release_delete()
        g.key(event)
        self.assertEqual(g.delete_selected.call_count,3)

    def test_delete_selected_uses_current_metadata_path(self):
        g=gallery_gui.Gallery.__new__(gallery_gui.Gallery)
        p=Path('a.json')
        g.selected=Mock(return_value=(p,{'image':'a.png'}))
        g.delete_record=Mock()
        g.delete_selected()
        g.delete_record.assert_called_once_with(p)
        g.selected.return_value=None
        g.delete_selected()
        g.delete_record.assert_called_once_with(p)
