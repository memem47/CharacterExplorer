import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import character_intro as ci
from paths import REPO

class IntroTests(unittest.TestCase):
    def setUp(self):
        self.d=ci.definitions(REPO/'defaults')
        self.d['styles'].update(ci.settings.read(REPO/'defaults/prompts/preferred_style.json'))
        self.s=dict(character='adult woman, black hair, blue uniform',styles=['従来の画風'],poses=['hand_on_hip'],background='white',count=1,seed='7')
        self.safety={'positive_add':['adult character'],'negative_add':['child']}
    def tags(self,style='従来の画風',portrait=False):
        p,n=ci.prompt(self.s,self.d,style,'hand_on_hip',self.safety,portrait=portrait)
        return set(ci.split(p)),set(ci.split(n))
    def test_baseline(self):
        ci.validate(self.s,self.d)
        self.d['positive'].append('clear silhouette') # old local configuration
        p,n=self.tags()
        self.assertTrue({'full body','black hair','one hand on hip','clean lineart','cel shading','detailed eyes','soft even front lighting','adult character'}<=p)
        self.assertTrue({'text','extra person','child','silhouette','faceless','underexposed','distorted face','bad anatomy'}<=n)
        self.assertNotIn('clear silhouette',p)
        self.assertNotIn('futuristic game character',p)
        with self.assertRaises(ValueError):ci.validate(dict(self.s,poses=[]),self.d)
    def test_style_replaces_base(self):
        p,n=self.tags('アニメ・セル画')
        self.assertIn('crisp cel shading',p)
        self.assertNotIn('cel shading',p)
        self.assertIn('blue uniform',p)
    def test_portrait(self):
        self.d['positive']=['head and shoulders portrait']
        p,n=self.tags(portrait=True)
        self.assertNotIn('full body',p)
        self.assertNotIn('cropped',n)
        self.assertIn('detailed eyes',p)
    def test_promoted(self):
        p,n=self.tags('暫定ベスト・改良透明感（T12）')
        self.assertIn('soft pastel colors',p)
