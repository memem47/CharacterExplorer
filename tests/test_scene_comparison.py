import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import scene_comparison as sc
class ComparisonTests(unittest.TestCase):
    def test_paired_conditions(self):
        common={'seed':123,'cfg':5,'a':'adult woman, white hair','b':'adult woman, black hair','composition':'上半身','style':'幻想・透明感'}
        rows=list(sc.variants(common,sc.conditions(1872,1280,60),'embroidery','fabric texture'))
        self.assertEqual([r[0] for r in rows],list('ABCDEF'))
        self.assertEqual([(r[1],r[2],r[3]['steps']) for r in rows],[(1872,1280,60),(1872,1280,32),(1536,1024,32),(1216,832,32),(1872,1280,60),(1872,1280,60)])
        self.assertTrue(all(r[3]['seed']==123 and r[3]['cfg']==5 for r in rows))
        self.assertEqual(rows[4][3]['composition'],'左右・全身')
        self.assertEqual(rows[5][3]['a'],common['a']+', embroidery')
        self.assertEqual(rows[0][3]['a'],common['a'])
        self.assertNotIn('steps',common)

    def test_experiment_description(self):
        for experiment,expected in ((1,'Fだけ'),(2,'G～L'),(3,'M～R'),(4,'S～W')):
            self.assertIn(expected,sc.experiment_description(experiment))
        self.assertIn('X～Z',sc.experiment_description(4))
        self.assertTrue(sc.experiment_description(99))

    def test_all_camera_cases(self):
        cases=sc.camera_check_cases()
        self.assertEqual(''.join(c[0] for c in cases),'STUVWXYZAA')
        self.assertEqual(len(cases),9)
        self.assertEqual([c[3:] for c in cases],[(1536,1024)]*5+[(1024,1536)]*4)
        self.assertEqual([c[1] for c in cases],['third']*5+['first']*4)
        self.assertIn('全視点確認',sc.experiment_description(5))
