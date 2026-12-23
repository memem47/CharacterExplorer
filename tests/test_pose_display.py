import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import gallery_model as gm
import pose_genes as pg
import bands

class PoseDisplayTests(unittest.TestCase):
    def test_numeric(self):
        genes={'pose_dynamic':75,'pose_symmetry':30,'pose_body':'front'}
        names=gm.pose_labels(genes)
        self.assertEqual(names['pose_dynamic'],bands.name(bands.find(pg.axis_bands('pose_dynamic'),75)))
        self.assertEqual(names['pose_body'],'正面')
        lines=gm.info_lines(Path('example/0001.json'),{'genes':genes,'pose_labels':names})
        self.assertIn('動的度: '+names['pose_dynamic'],lines)
        self.assertNotIn('pose_dynamic: 75',lines)
        self.assertEqual(genes['pose_dynamic'],75)
    def test_recorded_label(self):
        lines=gm.info_lines(Path('example/0001.json'),{'genes':{'pose_dynamic':75},'pose_labels':{'pose_dynamic':'生成時の名前'}})
        self.assertIn('動的度: 生成時の名前',lines)
