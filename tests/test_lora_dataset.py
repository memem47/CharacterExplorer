import sys,unittest,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import lora_dataset as ds
import character_library as lib

class DatasetTest(unittest.TestCase):
    def test_plan(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            lib.save('Test','blue hair, white tunic',root=root,portrait_prompt='blue hair, blue eyes')
            self.assertEqual(sum(c['target'] for c in ds.definition(root)['cases']),30)
            s=ds.request('Test','厳選・標準（Y08）',['face_front','full_back'],2,'42',root)
            self.assertEqual(s['count'],4)
            self.assertIn('back view',s['training_batches'][-1]['composition']['positive'])
            self.assertNotIn('direct eye contact',s['training_batches'][-1]['composition']['positive'])
    def test_empty_export(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):ds.export('Test',[],'test_character',Path(tmp))

    def test_variations_and_selection(self):
        import prompt_composer as pc
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            lib.save('Test','blue hair, steel armor',root=root)
            pc.save('outfit','Alternate',pc.part('red coat'),root)
            plan=ds.request('Test','厳選・標準（Y08）',['full_front'],2,'42',root,outfits=['Test','Alternate'],expressions=['face / smile'],backgrounds=['plain white background','plain gray background'])
            first,second=plan['training_batches']
            self.assertIn('steel armor',first['composition']['positive'])
            self.assertIn('red coat',second['training_caption'])
            self.assertIn('gentle smile',second['training_caption'])
            self.assertNotIn('blue hair',second['training_caption'])
            ds.save_selection('Test',{'image.json':'caption'},root)
            self.assertEqual(ds.load_selection('Test',root),{'image.json':'caption'})
            self.assertEqual(ds.load_selection('Other',root),{})

    def test_candidate_scope(self):
        meta={'genes':{'character_name':'Test','training_case':'face_front'}}
        self.assertTrue(ds.is_candidate(meta,'Test'))
        self.assertFalse(ds.is_candidate(meta,'Other'))
        self.assertFalse(ds.is_candidate({'genes':{'character_name':'Test'}},'Test'))
        self.assertFalse(ds.is_candidate(dict(meta,discard_candidate=True),'Test'))
