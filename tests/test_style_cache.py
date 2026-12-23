import sys,unittest,tempfile,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import style_explorer as se
from PIL import Image
class CacheTests(unittest.TestCase):
    def test_reuse(self):
        with tempfile.TemporaryDirectory() as t:
            home=Path(t);folder=home/'sessions'/'old';folder.mkdir(parents=True)
            base={k:{'inputs':{}} for k in ('3','4','11','14','16','17')}
            opts=dict(positive='solo',negative='blur',width=64,height=64,steps=18,cfg=5,seed=1)
            safety={'positive_add':['adult'],'negative_add':['nude']}
            rule={'positive_add':['lineart']}
            w=se.effective_workflow(base,opts,rule,safety);w['16']['inputs']['filename_prefix']='old'
            (folder/'session.json').write_text(json.dumps({'server':'local'}))
            (folder/'0001.json').write_text(json.dumps({'status':'completed','image':'0001.png','api_workflow':w}))
            Image.new('RGB',(64,64)).save(folder/'0001.png')
            args=({'server':'local'},base,opts,[('edit',rule,{}),('ref',rule,{})],safety,home)
            self.assertEqual(set(se.find_existing(*args)),{'edit','ref'})
            self.assertFalse(se.find_existing(args[0],base,{**opts,'seed':2},*args[3:]))
            (folder/'0001.png').unlink()
            self.assertFalse(se.find_existing(*args))
