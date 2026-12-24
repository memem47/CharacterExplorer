"""Remember only the last active named profile, independently of generation settings."""
import json
import os
import tempfile
from pathlib import Path
from paths import ROOT

def read(root=ROOT):
    try:
        data=json.loads((Path(root)/'gui_session.json').read_text(encoding='utf-8'))
        name=data.get('last_profile')
        return name if isinstance(name,str) and name.strip() and len(name)<=80 else None
    except (OSError,ValueError,AttributeError,TypeError):
        return None

def save(name,root=ROOT):
    root=Path(root)
    root.mkdir(parents=True,exist_ok=True)
    fd,path=tempfile.mkstemp(prefix='.gui_session-',suffix='.tmp',dir=root)
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as f:
            json.dump({'last_profile':name},f,ensure_ascii=False,indent=2)
            f.write('\n')
        os.replace(path,root/'gui_session.json')
    finally:
        Path(path).unlink(missing_ok=True)
