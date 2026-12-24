"""Common image output and backward-compatible recursive catalog."""
import datetime,uuid
from pathlib import Path
from paths import ROOT

def directory(root=ROOT):
    p=Path(root)/'images';p.mkdir(parents=True,exist_ok=True);return p

def run_id():
    return datetime.datetime.now().strftime('%Y%m%d_%H%M%S_%f')+'_'+uuid.uuid4().hex

def names(folder,run,count):
    result=[f'{run}_{i:04d}' for i in range(1,count+1)]
    if any((folder/(n+ext)).exists() for n in result for ext in ('.json','.png')):
        raise FileExistsError('生成ファイル名が重複しました')
    return result

def catalog(root=ROOT,folder=None):
    import engine
    root=Path(root).resolve()
    roots=[Path(folder)] if folder is not None else [root/k for k in ('images','profiles','experiments','derived','evolution')]
    items={}
    for base in roots:
        for p in base.rglob('*.json'):
            try:
                p=p.resolve()
                if not p.is_relative_to(root):continue
                m=engine.load_json(p)
                if not isinstance(m,dict) or m.get('status')!='completed':continue
                name=m.get('image')
                if not isinstance(name,str) or Path(name).name!=name or Path(name).suffix.lower()!='.png':continue
                image=(p.parent/name).resolve()
                if image.parent!=p.parent or not image.is_file():continue
                items[image]=(p,m)
            except (ValueError,KeyError,OSError,TypeError):continue
    return sorted(items.values(),key=lambda x:str(x[0]),reverse=True)
