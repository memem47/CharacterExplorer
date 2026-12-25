import sys,unittest,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import scene_prompt_trial as t
class TrialTests(unittest.TestCase):
    def test_negative(self):
        self.assertEqual(t.clean_negative('multiple characters, cropped, extra person, gore',{}),'extra person, gore')
        self.assertEqual(t.clean_negative('cropped, gore',{'negative_add':['cropped']}),'cropped, gore')
    def test_regions(self):
        w=json.loads((Path(__file__).resolve().parents[1]/'defaults/workflows/sdxl_api.json').read_text())
        w['11']['inputs'].update(width=1536,height=1024)
        g={'a':'adult knight, red cloak','b':'adult knight, blue cloak'}
        def prompt(g,lib,safety):return 'two knights, character A: '+g['a']+', character B: '+g['b']+', duel',''
        x,m=t.regional(w,g,{}, {},prompt)
        self.assertEqual(x['9103']['inputs']['width'],768)
        self.assertEqual(x['9104']['inputs']['x'],768)
        self.assertNotIn('red cloak',m['global'])
        self.assertIn('red cloak',m['left'])
        self.assertEqual(x['14']['inputs']['positive'],['9106',0])
        self.assertEqual(w['14']['inputs']['positive'],['3',0])
    def test_compact(self):
        self.assertEqual(t.compact('adult woman, human face, tall black boots, sword'),'adult woman, sword')
