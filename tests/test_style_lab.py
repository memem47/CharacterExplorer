import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from style_lab import History,difference,rule_from_text
class LabTests(unittest.TestCase):
    def test_history(self):
        h=History();h.add({'a':1});h.add({'a':2})
        self.assertEqual(h.move(-1),{'a':1})
        self.assertEqual(h.move(1),{'a':2})
        h.move(-1);h.add({'a':3})
        self.assertEqual(h.move(1),{'a':3})
    def test_diff(self):
        self.assertEqual(difference({'positive_add':['x','y']},{'positive_add':['y','z']})['positive_add'],{'edit_only':['x'],'reference_only':['z']})
    def test_rule(self):
        self.assertEqual(rule_from_text({'positive_add':'a, b, a'})['positive_add'],['a','b'])
