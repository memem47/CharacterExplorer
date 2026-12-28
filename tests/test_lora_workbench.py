import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from lora_local_classifier import cluster
class WorkbenchTest(unittest.TestCase):
    def test_complete_link_no_chain(self):
        self.assertEqual(cluster([[1,.9,.4],[.9,1,.85],[.4,.85,1]],.8),[[0,1],[2]])
    def test_empty(self):
        self.assertEqual(cluster([], .8),[])
