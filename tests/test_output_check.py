import sys,tempfile,unittest,io
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import output_check,engine
try:from PIL import Image
except ImportError:Image=None
class OutputTests(unittest.TestCase):
    @unittest.skipIf(Image is None,'Pillow required')
    def test_flags(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/'a.png';Image.new('RGBA',(32,48),(0,0,0,0)).save(p)
            q=output_check.inspect(p,{'width':64,'height':48})
            self.assertEqual(set(q['flags']),{'size_mismatch','fully_transparent'})
            self.assertIn('exact_duplicate',output_check.scan([(p.with_suffix('.json'),{'image':'a.png'})]*2)[1][1]['flags'])
            p.write_bytes(b'broken')
            self.assertEqual(output_check.inspect(p,{})['flags'],['unreadable'])
    def test_lock(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)
            with engine.run_lock(p):
                with self.assertRaises(RuntimeError):
                    with engine.run_lock(p):pass
            self.assertFalse((p/'.generation.lock').exists())
    def test_atomic_json(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/'a.json';engine.save_json(p,{'x':1});engine.save_json(p,{'x':2})
            self.assertEqual(engine.load_json(p),{'x':2})
            self.assertEqual(list(Path(t).iterdir()),[p])
