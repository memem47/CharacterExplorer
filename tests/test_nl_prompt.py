import sys,unittest,json
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import nl_prompt_converter as c
import ollama_client as oc

class NLPromptTest(unittest.TestCase):
    def test_scope(self):
        original={k:{**dict.fromkeys(c.FIELDS,''),'enabled':True} for k in c.AXES}
        original['character']['positive']='blue hair'
        value={'outfit':{**dict.fromkeys(c.FIELDS,''),'positive':'black armor'}}
        result=c.merge(original,value,['outfit'])
        self.assertEqual(result['character'],original['character'])
        self.assertEqual(result['outfit']['positive'],'black armor')
        self.assertEqual(original['outfit']['positive'],'')
        with self.assertRaises(ValueError):c.merge(original,value,['character'])
    def test_schema_and_response(self):
        value={'pose':{**dict.fromkeys(c.FIELDS,''),'positive':'standing'}}
        with patch.object(oc,'generate',return_value={'response':json.dumps(value),'total_duration':1000000000}) as generate:
            result,seconds=c.convert('立つ',['pose'],'qwen3:4b')
            self.assertEqual(result,value);self.assertEqual(seconds,1)
            self.assertEqual(generate.call_args.args[3]['required'],['pose'])
    def test_no_remote(self):
        with self.assertRaises(ValueError):oc.request('/api/tags','https://example.com')
