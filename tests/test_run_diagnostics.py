import sys,tempfile,unittest
from pathlib import Path
from urllib.error import URLError
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from run_diagnostics import Journal,read_events,summarize,classify
class DiagnosticTests(unittest.TestCase):
    def test_classification(self):
        self.assertEqual(classify(TimeoutError(),'wait'),'job_timeout')
        self.assertEqual(classify(URLError('offline'),'connect'),'connection_error')
        self.assertEqual(classify(RuntimeError('CUDA out of memory'),'server_error'),'gpu_memory_suspected')
    def test_sessions(self):
        with tempfile.TemporaryDirectory() as t:
            j=Journal(t);j.event('run_start');j.failure(TimeoutError(),'wait');j.event('run_end',result='error')
            self.assertIn('job_timeout',summarize(t))
            k=Journal(t);k.event('run_start')
            self.assertIn('終了記録なし',summarize(t))
            self.assertNotIn('job_timeout',summarize(t))
            self.assertEqual(len(read_events(t)),4)
    def test_truncated_line(self):
        with tempfile.TemporaryDirectory() as t:
            j=Journal(t);j.event('run_start')
            with j.path.open('a',encoding='utf-8') as out:out.write('{')
            self.assertEqual(len(read_events(t)),1)
