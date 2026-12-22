"""Append-only local execution diagnostics; never resubmit or modify saved plans."""
import datetime
import json
import os
import time
import uuid
from urllib.error import HTTPError, URLError
from pathlib import Path

def classify(error,phase):
    if isinstance(error,KeyboardInterrupt):return 'keyboard_interrupt'
    if isinstance(error,HTTPError):return 'http_error'
    if isinstance(error,TimeoutError):return 'job_timeout' if phase=='wait' else 'io_timeout'
    if isinstance(error,URLError):return 'connection_error'
    if phase=='server_error':
        return 'gpu_memory_suspected' if any(x in str(error).lower() for x in ('out of memory','cuda oom','outofmemoryerror')) else 'server_error'
    if phase=='output':return 'invalid_output'
    if phase=='save':return 'save_error'
    if phase=='gpu_cooling':return 'gpu_safety_stop'
    if phase=='resume_check':return 'resume_check_failed'
    return 'unexpected_error'

class Journal:
    def __init__(self,folder):
        self.path=Path(folder)/'run_events.jsonl'
        self.session=uuid.uuid4().hex
        self.started=time.monotonic()
    def event(self,event,**fields):
        row=dict(time=datetime.datetime.now().astimezone().isoformat(timespec='seconds'),session=self.session,pid=os.getpid(),elapsed_seconds=round(time.monotonic()-self.started,3),event=event,**fields)
        try:
            with self.path.open('a',encoding='utf-8') as out:
                out.write(json.dumps(row,ensure_ascii=False)+'\n')
                out.flush()
        except OSError as e:print('Diagnostic log unavailable:',e,flush=True)
    def failure(self,error,phase,**fields):
        cause=classify(error,phase)
        self.event('error',phase=phase,cause=cause,error_type=type(error).__name__,message=str(error)[:2000],**fields)
        return cause

def read_events(folder):
    path=Path(folder)/'run_events.jsonl'
    if not path.exists():return []
    rows=[]
    with path.open(encoding='utf-8') as src:
        for line in src:
            try:
                value=json.loads(line)
                if isinstance(value,dict):rows.append(value)
            except ValueError:continue
    return rows

def summarize(folder):
    rows=read_events(folder)
    if not rows:return '診断ログなし（旧バージョンまたは実行前）'
    session=rows[-1].get('session')
    rows=[x for x in rows if x.get('session')==session]
    last=rows[-1];error=next((x for x in reversed(rows) if x.get('event')=='error'),None)
    if last.get('event') not in ('run_end','resume_end'):
        result='終了記録なし：実行中、強制終了、電源断等の可能性（原因未確定）'
    else:result=str(last.get('result','終了'))
    if error:result+=' / '+str(error.get('cause'))+' / '+str(error.get('phase'))+' / '+str(error.get('message',''))
    return str(last.get('time',''))+' | '+result
