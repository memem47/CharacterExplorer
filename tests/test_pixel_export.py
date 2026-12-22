import sys,tempfile,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import pixel_export as px
try:from PIL import Image
except ImportError:Image=None
@unittest.skipIf(Image is None,'Install requirements-pixel.txt')
class PixelTests(unittest.TestCase):
    def test_export(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);p=root/'source.png'
            im=Image.new('RGBA',(80,120));im.putdata([(x*3%256,y*2%256,(x+y)%256,255 if x>10 else 0) for y in range(120) for x in range(80)]);im.save(p)
            before=p.read_bytes()
            for dither in ('none','floyd'):
                folder,info=px.export(p,root/'out',32,32,8,3,dither)
                with Image.open(folder/'sprite.png') as a,Image.open(folder/'preview.png') as b:
                    self.assertEqual(a.size,(32,32));self.assertEqual(b.size,(96,96))
                    self.assertLessEqual(len({v[:3] for v in a.getdata() if v[3]}),8)
                    self.assertEqual(set(a.getchannel('A').getdata()),{0,255})
                    self.assertEqual(a.resize((96,96),Image.Resampling.NEAREST).tobytes(),b.tobytes())
                self.assertEqual(info['content_size'],[21,32])
            self.assertEqual(p.read_bytes(),before)
            a,_=px.export(p,root/'out',32,32,8,3);b,_=px.export(p,root/'out',32,32,8,3)
            self.assertNotEqual(a,b)
    def test_invalid(self):
        with self.assertRaises(ValueError):px.validate(0,32,8,1,'none')
    def test_methods(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/'source.png'
            im=Image.new('RGBA',(80,120))
            im.putdata([(x*3%256,y*2%256,(x+y)%256,255 if x>10 else 0) for y in range(120) for x in range(80)])
            im.save(p)
            baseline=px.convert(p,32,48,16,1)[0]
            for method in ('outline','contrast','combined'):
                a,_,info=px.convert(p,32,48,16,1,method=method,strength=75)
                self.assertEqual(a.size,(32,48))
                self.assertLessEqual(info['actual_colors'],16)
                self.assertEqual(a.getchannel('A').tobytes(),baseline.getchannel('A').tobytes())
                self.assertEqual(info['method'],method)
                self.assertEqual(px.convert(p,32,48,16,1,method=method,strength=0)[0].tobytes(),baseline.tobytes())
