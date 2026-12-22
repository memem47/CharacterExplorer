import sys,unittest,json,copy
from pathlib import Path
REPO=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(REPO/'src'))
import selector_repair as repair
import explorer as ex
class RepairTests(unittest.TestCase):
    def test_edited_pose(self):
        c=json.loads((REPO/'defaults/config.json').read_text(encoding='utf-8'))
        lib={p.stem:json.loads(p.read_text(encoding='utf-8')) for p in (REPO/'defaults/prompts').glob('*.json')}
        lib['pose']={'new':{'positive_add':['walking pose']}}
        before=copy.deepcopy(c)
        fixed,changes=repair.reconcile(c,lib)
        self.assertEqual(c,before)
        self.assertEqual(fixed['pose'],{'mode':'random','candidates':['new']})
        self.assertTrue(any(x.startswith('pose:') for x in changes))
        self.assertEqual(ex.domains(ex.parser().parse_args([]),fixed,lib)['pose'],['new'])
