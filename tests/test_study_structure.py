import unittest
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import study_structure as sr

class StudyStructureTests(unittest.TestCase):
    def test_unknown_and_failure(self):
        good=dict.fromkeys(sr.ITEMS,'ok')
        rows=[dict(available=True,rating=4,study_structure_review=good),
              dict(available=True,rating=5),
              dict(available=True,rating=2,study_structure_review={'framing':'bad'}),
              dict(available=False,rating=5,study_structure_review=good)]
        q=sr.summary(rows)
        self.assertEqual(q['overall'],dict(ok=1,bad=1,unknown=1))
        self.assertEqual(q['mean_normal_preference'],4)
        self.assertEqual(q['normal_rated'],1)
