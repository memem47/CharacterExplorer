import sys,tempfile,unittest,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import profiles,resume

class AppendPendingTests(unittest.TestCase):
    def test_existing_pending_slots_are_reserved(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)
            (folder/'runs').mkdir()
            (folder/'runs'/'old.json').write_text(json.dumps({'planning_complete':True,'slots':['0001','0002']}))
            for n,status in [('0001','completed'),('0002','planned')]:
                (folder/(n+'.json')).write_text(json.dumps({'run_id':'old','image':n+'.png','status':status}))
            (folder/'0001.png').touch()
            self.assertTrue(profiles.pending(folder))
            self.assertEqual(profiles.slots(folder,2),['0003','0004'])
            (folder/'runs'/'new.json').write_text(json.dumps({'planning_complete':True,'slots':['0003']}))
            (folder/'0003.json').write_text(json.dumps({'run_id':'new','image':'0003.png','status':'planned'}))
            self.assertEqual(profiles.slots(folder,1),['0004'])
            _,_,plans,_=resume.inspect_profile(folder)
            self.assertEqual([m['image'] for m in plans],['0002.png'] if 'old' > 'new' else ['0003.png'])
            self.assertTrue((folder/'0002.json').exists())
