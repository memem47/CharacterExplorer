import unittest,sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import profiles
class ProfileTests(unittest.TestCase):
    def test_slots(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)
            for n in ('0001.json','0003.png','0005.json','0005.png'):(p/n).touch()
            self.assertEqual(profiles.slots(p,4),['0002','0004','0006','0007'])
    def test_save_load(self):
        with tempfile.TemporaryDirectory() as t:
            p=profiles.save('試験',{'config':{}},t)
            self.assertEqual(profiles.load('試験',t),{'config':{}})
            (p/'0001.json').touch()
            profiles.save('試験',{'config':{'changed':1}},t)
            self.assertEqual(profiles.load('試験',t),{'config':{'changed':1}})
            self.assertTrue((p/'0001.json').exists())
    def test_names(self):
        self.assertNotEqual(profiles.name_key('A'),profiles.name_key('B'))
        self.assertEqual(profiles.name_key('A'),profiles.name_key('a'))
