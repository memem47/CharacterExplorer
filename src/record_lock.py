"""Short cross-process advisory lock for local image record transactions."""
from contextlib import contextmanager
import os
import time
from pathlib import Path

@contextmanager
def hold(folder):
    # Keep the lock file itself: removing an open lock file would split the lock.
    path=Path(folder)/'.records.lock'
    with path.open('a+b') as f:
        f.seek(0,2)
        if f.tell()==0:f.write(b'0');f.flush()
        f.seek(0)
        if os.name=='nt':
            import msvcrt
            deadline=time.monotonic()+10
            while True:
                try:msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1);break
                except OSError:
                    if time.monotonic()>=deadline:raise RuntimeError('画像保存処理中です。再試行してください')
                    time.sleep(.025)
            try:yield
            finally:
                f.seek(0);msvcrt.locking(f.fileno(),msvcrt.LK_UNLCK,1)
        else:
            import fcntl
            fcntl.flock(f.fileno(),fcntl.LOCK_EX)
            try:yield
            finally:fcntl.flock(f.fileno(),fcntl.LOCK_UN)

def deleted(folder,meta):
    run=meta.get('run_id')
    p=Path(folder)/'runs'/(str(run)+'.json') if run else Path(folder)/'experiment.json'
    if not p.is_file():return False
    import json
    return Path(meta['image']).stem in json.loads(p.read_text(encoding='utf-8-sig')).get('deleted_slots',[])
