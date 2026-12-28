import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from PIL import Image,ImageDraw
import pixel_study as p

class PixelStudyTest(unittest.TestCase):
    def test_cutout_and_palette(self):
        im=Image.new('RGB',(40,60),'white')
        d=ImageDraw.Draw(im);d.rectangle((10,10,29,49),fill='blue');d.rectangle((15,20,24,30),fill='white')
        cut=p.cutout(im)
        self.assertEqual(cut.size,(20,40))
        self.assertEqual(cut.getpixel((10,15)),(255,255,255,255))
        for size in (64,96):
            frames=p.sprites([cut,cut],size,16)
            self.assertEqual(frames[0].size,(size,size))
            self.assertEqual(frames[0].getchannel('A').getbbox()[3],size-3)
            self.assertLessEqual(len({v[:3] for im in frames for v in im.getdata() if v[3]}),16)
