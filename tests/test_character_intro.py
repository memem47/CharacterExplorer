import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import character_intro as ci
from paths import REPO
class IntroTests(unittest.TestCase):
    def test_prompt(self):
        d=ci.definitions(REPO/'defaults')
        # Promoted styles are intentionally excluded from historical default experiments.
        d['styles'].update(ci.settings.read(REPO/'defaults/prompts/preferred_style.json'))
        s=dict(character='adult woman, black hair, blue uniform',styles=[d['default_style']],poses=['hand_on_hip'],background='white',count=1,seed='7')
        ci.validate(s,d)
        p,n=ci.prompt(s,d,s['styles'][0],s['poses'][0],{'positive_add':['adult character'],'negative_add':['child']})
        for tag in ('full body','black hair','one hand on hip','soft pastel colors','adult character'):self.assertIn(tag,p)
        for tag in ('text','extra person','child'):self.assertIn(tag,n)
        with self.assertRaises(ValueError):ci.validate(dict(s,poses=[]),d)
