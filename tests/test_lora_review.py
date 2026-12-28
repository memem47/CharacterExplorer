import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import lora_review_gui as review

class ReviewTest(unittest.TestCase):
    def test_page_wrap(self):
        rows=list(range(25))
        self.assertEqual(review.page_rows(rows,-1),([24],1,2))
        self.assertEqual(review.page_rows(rows,2),(list(range(24)),0,2))
        self.assertEqual(review.page_rows([],8),([],0,1))
