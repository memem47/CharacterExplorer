import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import framing
class FramingTests(unittest.TestCase):
    def test_off(self):
        self.assertEqual(framing.apply('standing, close-up','text',False),('standing, close-up','text'))
    def test_on(self):
        p,n=framing.apply('standing, close-up, full body','text, full body',True)
        self.assertIn('standing',p.split(', '))
        self.assertNotIn('close-up',p.split(', '))
        self.assertEqual(p.split(', ').count('full body'),1)
        self.assertNotIn('full body',n.split(', '))
        self.assertIn('cropped',n.split(', '))
