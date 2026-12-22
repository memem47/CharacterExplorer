import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

REPO = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(REPO/'src'), str(REPO/'tools')]
import explorer as ex
import quality
from migrate import migrate
from init_local import initialize


class Regression(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.source = self.root/'old'
        initialize(REPO/'defaults', self.source, 'test.safetensors')
        self.dest = self.root/'local'
        migrate(self.source, self.dest)
        self.patches = [patch.object(ex, 'ROOT', self.dest), patch.object(ex.old, 'ROOT', self.dest)]
        for p in self.patches: p.start(); self.addCleanup(p.stop)

    def test_migration_no_overwrite(self):
        before = (self.source/'config.json').read_bytes()
        p = self.dest/'prompts/base.json'; p.write_text('local edit')
        (self.source/'experiments/run').mkdir(parents=True)
        (self.source/'experiments/run/0001.json').write_text('{"rating": 5}')
        copied, skipped = migrate(self.source, self.dest)
        self.assertIn('config.json', skipped)
        self.assertEqual(p.read_text(), 'local edit')
        self.assertEqual((self.source/'config.json').read_bytes(), before)
        self.assertEqual((self.dest/'experiments/run/0001.json').read_text(), '{"rating": 5}')
        self.assertFalse(migrate(self.source, self.dest)[0])

    def test_modes_and_plan_metadata(self):
        for mode, expected in [('low',(640,936,16)),('standard',(832,1216,28)),('high',(1248,1824,28)),('ultra',(1664,2432,28))]:
            a=ex.parser().parse_args(['--dry-run','--count','3','--quality',mode,'--search-seed','4','--allow-duplicates'])
            folder, plans=ex.plan(a)
            self.assertEqual(len(plans),3)
            for m in plans:
                self.assertEqual((m['width'],m['height'],m['steps']),expected)
                self.assertEqual(m['quality'],mode)
                self.assertNotIn('quality',m['genes'])
                self.assertEqual(m['api_workflow']['11']['inputs']['batch_size'],1)
            self.assertEqual(ex.old.load_json(folder/'experiment.json')['config']['quality'],mode)
        self.assertEqual(ex.old.load_json(self.dest/'workflows/sdxl_api.json')['11']['inputs']['width'],832)

    def test_standard_preserves_custom_and_invalid(self):
        c,lib=ex.load();w=ex.old.load_json(self.dest/c['workflow']);w['11']['inputs']['width']=768;c['steps']=[30]
        cc,ww=quality.effective(c,w,'standard')
        self.assertEqual(cc['steps'],[30]);self.assertEqual(ww['11']['inputs']['width'],768)
        with self.assertRaises(ValueError):quality.effective(c,w,'random')
        c['quality_presets']['low']['steps']=0
        with self.assertRaises(ValueError):quality.effective(c,w,'low')

    def test_ultra_missing_local_preset_and_custom_override(self):
        c,lib=ex.load();w=ex.old.load_json(self.dest/c['workflow'])
        c['refinement_presets'].pop('ultra',None)
        cc,ww=quality.effective(c,w,'ultra')
        self.assertEqual((ww['11']['inputs']['width'],ww['11']['inputs']['height'],cc['steps']),(832,1216,[28]))
        _,info=quality.finalize(cc,ww)
        self.assertEqual((info['width'],info['height']),(1664,2432))
        self.assertEqual(w['11']['inputs']['width'],832)
        c['refinement_presets']['ultra']={'scale':1.5,'steps':64,'denoise':.2}
        cc,ww=quality.effective(c,w,'ultra')
        _,info=quality.finalize(cc,ww)
        self.assertEqual((info['width'],info['height'],info['refinement']['steps']),(1248,1824,64))
        c['refinement_presets']['ultra']['steps']=0
        with self.assertRaises(ValueError):quality.effective(c,w,'ultra')

    def test_pose_and_evolution_compatibility(self):
        for name in ex.pg.PRESETS:
            a=ex.parser().parse_args(['--count','1','--pose-preset',name])
            folder,plans=ex.plan(a)
            self.assertTrue(all(k in plans[0]['genes'] for k in ex.pg.AXES))
            self.assertIn('nude',plans[0]['negative_prompt'])
        old={'rating':5,'genes':{'color':'navy','steps':28},'generation':0}
        a=ex.parser().parse_args(['--count','3','--evolve','--mutation','0','--quality','high','--pose-preset','戦闘態勢'])
        with patch.object(ex,'catalog',return_value=[(self.dest/'old.json',old)]):
            _,plans=ex.plan(a)
        self.assertTrue(all(m['steps']==28 and m['quality_details']['refinement']['steps']==20 and m['generation']==1 for m in plans))
        self.assertTrue(all(m['genes']['color']=='navy' for m in plans))

    def test_workflow_escape(self):
        from paths import workflow_path
        with self.assertRaises(ValueError):workflow_path(self.dest,'../external.json')

if __name__=='__main__': unittest.main()
