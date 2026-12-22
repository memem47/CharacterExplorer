import sys,unittest,threading
from pathlib import Path
from unittest.mock import Mock,patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import gpu_cooling as gc
def sample(t):return dict(temperature_c=t,power_w=100,utilization_pct=50,memory_mib=2000)
class CoolingTests(unittest.TestCase):
    def test_disabled(self):
        with patch.object(gc,'read_gpu') as read:
            self.assertTrue(gc.Cooling({},Mock()).before_submit())
            read.assert_not_called()
    def test_hysteresis(self):
        c=gc.Cooling({'enabled':True},Mock())
        with patch.object(gc,'read_gpu',side_effect=[sample(76),sample(70),sample(65)]),patch.object(c,'wait',return_value=False):
            self.assertTrue(c.before_submit())
            self.assertFalse(c.hot)
            self.assertEqual(c.temperatures,[76,70,65])
    def test_failure_blocks(self):
        c=gc.Cooling({'enabled':True},Mock())
        with patch.object(gc,'read_gpu',side_effect=gc.CoolingError('offline')):
            with self.assertRaises(gc.CoolingError):c.before_submit()
    def test_stop(self):
        stop=threading.Event();stop.set()
        with patch.object(gc,'read_gpu') as read:
            self.assertFalse(gc.Cooling({'enabled':True},Mock(),stop).before_submit())
            read.assert_not_called()
    def test_validation(self):
        with self.assertRaises(ValueError):gc.settings({'high_c':65,'resume_c':65})
