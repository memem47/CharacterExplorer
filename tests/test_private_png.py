import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import private_png,local_password

class PrivatePNGTests(unittest.TestCase):
    def test_roundtrip(self):
        raw=private_png.PNG+b'example'
        packed=private_png.pack(raw)
        self.assertFalse(packed.startswith(private_png.PNG))
        self.assertEqual(private_png.unpack(packed),raw)
        self.assertEqual(private_png.pack(packed),packed)
        with self.assertRaises(ValueError):private_png.unpack(packed+b'x')
    def test_password(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            local_password.create('test-password',root)
            self.assertTrue(local_password.verify('test-password',root))
            self.assertFalse(local_password.verify('wrong',root))
            self.assertNotIn('test-password',local_password.path(root).read_text())
    def test_conversion(self):
        try:from PIL import Image
        except ImportError:self.skipTest('Pillow not installed')
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'test.png';Image.new('RGB',(3,4)).save(p)
            raw=p.read_bytes()
            self.assertTrue(private_png.convert(p,True))
            with private_png.open_image(p) as im:self.assertEqual(im.size,(3,4))
            self.assertFalse(private_png.convert(p,True))
            self.assertTrue(private_png.convert(p,False))
            self.assertEqual(p.read_bytes(),raw)
