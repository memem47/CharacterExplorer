import sys,tempfile,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import character_library as lib

class CharacterLibraryTests(unittest.TestCase):
    def test_save_load(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            meta={'asset_type':'scene','genes':{'shot_mode':'third','a':'silver hair','b':'black hair'}}
            p,note=lib.extract(meta,'b')
            self.assertEqual(p,'black hair')
            lib.save('人物B',p,meta,'b',root)
            self.assertEqual(lib.listing(root),['人物B'])
            self.assertEqual(lib.load('人物B',root)['prompt'],p)
            with self.assertRaises(FileExistsError):lib.save('人物B','new',root=root)
            lib.save('人物B','new',root=root,overwrite=True)
            self.assertEqual(lib.load('人物B',root)['prompt'],'new')
    def test_trace(self):
        meta={'asset_type':'character','prompt_trace':[{'source':'hairstyle.json / short','positive_add':['short hair']},{'source':'background.json / white','positive_add':['white background']}]}
        self.assertEqual(lib.extract(meta,'character')[0],'short hair')
    def test_portrait(self):
        meta={'asset_type':'scene','genes':{'shot_mode':'first','camera_distance':'顔アップ','single_prompt_trace':[{'source':'haircolor','positive_add':['silver hair']},{'source':'first_person_action','positive_add':['speaking']}]}}
        self.assertEqual(lib.extract(meta,'a')[0],'silver hair')

    def test_import_preserves_existing(self):
        import json
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);p=root/'import.json'
            lib.save('A','old',root=root)
            p.write_text(json.dumps([{'name':'A','prompt':'new'},{'name':'B','prompt':'blue hair','portrait_prompt':'blue eyes'}]),encoding='utf-8')
            self.assertEqual(lib.import_presets(p,root),(['B'],['A']))
            self.assertEqual(lib.load('A',root)['prompt'],'old')
            self.assertEqual(lib.load('B',root)['portrait_prompt'],'blue eyes')

    def test_import_explicit_update(self):
        import json
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);p=root/'import.json'
            lib.save('A','old',root=root,portrait_prompt='old face')
            p.write_text(json.dumps([{'name':'A','prompt':'new','portrait_prompt':'new face'}]),encoding='utf-8')
            self.assertEqual(lib.import_presets(p,root),([],['A']))
            self.assertEqual(lib.import_presets(p,root,overwrite=True),(['A'],[]))
            self.assertEqual(lib.load('A',root)['prompt'],'new')
            self.assertEqual(lib.load('A',root)['portrait_prompt'],'new face')

    def test_manage_records(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            lib.save('Old','full',root=root,portrait_prompt='face')
            lib.edit_record('Old','New','updated','new face',root)
            self.assertEqual(lib.listing(root),['New'])
            lib.edit_record('New','Copy','updated','new face',root,duplicate=True)
            self.assertEqual(lib.load('Copy',root)['portrait_prompt'],'new face')
            with self.assertRaises(FileExistsError):lib.edit_record('New','Copy','x','',root)
            lib.delete_record('New',root)
            p=root/'export.json';lib.export_presets(p,['Copy'],root)
            self.assertEqual(lib.import_presets(p,root),([],['Copy']))
            self.assertEqual(lib.listing(root),['Copy'])
