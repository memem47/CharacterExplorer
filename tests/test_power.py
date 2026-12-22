import sys,unittest
from pathlib import Path
from unittest.mock import patch,Mock
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import power
class PowerTests(unittest.TestCase):
    def test_acquire_release(self):
        api=Mock(return_value=1)
        with patch.object(power.sys,'platform','win32'),patch.object(power,'_windows_api',return_value=api):
            with power.prevent_sleep() as active:self.assertTrue(active)
        self.assertEqual([c.args[0] for c in api.call_args_list],[0x80000001,0x80000000])
    def test_exception_release(self):
        api=Mock(return_value=1)
        with patch.object(power.sys,'platform','win32'),patch.object(power,'_windows_api',return_value=api):
            with self.assertRaises(ValueError):
                with power.prevent_sleep():raise ValueError('failure')
        self.assertEqual(api.call_args_list[-1].args[0],0x80000000)
    def test_disabled(self):
        with patch.object(power,'_windows_api') as api:
            with power.prevent_sleep(False) as active:self.assertFalse(active)
            api.assert_not_called()
    def test_failure(self):
        api=Mock(return_value=0);notify=Mock()
        with patch.object(power.sys,'platform','win32'),patch.object(power,'_windows_api',return_value=api):
            with power.prevent_sleep(notify=notify) as active:self.assertFalse(active)
        notify.assert_called_once();api.assert_called_once()
