import unittest,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import style_explorer as s
class StyleTests(unittest.TestCase):
    def test_compose(self):
        p,n=s.compose('subject, old','blur',{'positive_remove':['old'],'positive_add':['new']},{'positive_add':['adult'],'negative_add':['nude']})
        self.assertEqual(p,'subject, new, adult')
        self.assertEqual(n,'blur, nude')
    def test_candidates(self):
        atoms={'line':{'a':['a'],'b':['b']},'shade':{'a':['c'],'b':['d']}}
        result=s.candidates({},atoms,4,123)
        self.assertEqual(len(result),4)
        self.assertEqual(result,s.candidates({},atoms,4,123))
    def test_export(self):
        self.assertEqual(s.export_rule('test',{'positive_add':['line']}),{'test':{'positive_add':['line']}})
