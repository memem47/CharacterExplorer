"""Named immutable generation snapshots and reusable numbered output slots."""
import copy, hashlib, json, uuid, datetime, re
from pathlib import Path
import engine, settings
from paths import ROOT, workflow_path

def name_key(name):
    name=name.strip()
    if not name or len(name)>80:raise ValueError('設定名は1〜80文字')
    return hashlib.sha256(name.casefold().encode('utf-8')).hexdigest()[:24]

def directory(name,root=ROOT):
    return Path(root)/'profiles'/name_key(name)

def listing(root=ROOT):
    result=[]
    for p in (Path(root)/'profiles').glob('*/profile.json'):
        try:result.append(settings.read(p)['name'])
        except (OSError,ValueError,KeyError):continue
    return sorted(result,key=str.casefold)

def snapshot(config,lib,workflow,root=ROOT):
    c=copy.deepcopy(config);c.pop('profile_name',None)
    overrides={k:engine.load_json(workflow_path(Path(root),v)) for k,v in c.get('asset_workflows',{}).items()}
    return dict(config=c,prompts=copy.deepcopy(lib),workflow=copy.deepcopy(workflow),asset_workflows=overrides)

def save(name,data,root=ROOT):
    name=name.strip();folder=directory(name,root);folder.mkdir(parents=True,exist_ok=True)
    with engine.run_lock(folder):
        p=folder/'profile.json'
        if p.exists():
            old=settings.read(p)
            if old['name']!=name:raise ValueError('同名設定が存在します（大文字小文字を区別しません）')
            if old['snapshot']!=data:
                # Never relabel existing output with different generation conditions.
                if any(x.is_file() and x.stem.isdecimal() for x in folder.iterdir()):
                    raise ValueError('画像または計画がある設定は上書きできません。別名で保存してください。')
                engine.save_json(p,dict(name=name,snapshot=data))
        else:engine.save_json(p,dict(name=name,snapshot=data))
    return folder

def load(name,root=ROOT):
    p=directory(name,root)/'profile.json'
    data=settings.read(p)
    if data['name']!=name:raise ValueError('設定名が一致しません')
    return data['snapshot']

def slots(folder,count):
    occupied={int(p.stem) for p in Path(folder).iterdir() if p.stem.isdecimal() and p.suffix.lower() in ('.json','.png')}
    result=[];n=1
    while len(result)<count:
        if n not in occupied:result.append(f'{n:04d}')
        n+=1
    return result

def new_run(folder,manifest):
    run=datetime.datetime.now().strftime('%Y%m%d_%H%M%S_%f')+'_'+uuid.uuid4().hex[:8]
    path=folder/'runs'/(run+'.json')
    engine.save_json(path,manifest)
    return run,path

def pending(folder):
    # The run ID distinguishes reused slots from older historical records.
    for p in sorted((Path(folder)/'runs').glob('*.json')):
        m=settings.read(p)
        if not m.get('planning_complete'):continue
        for stem in m['slots']:
            q=Path(folder)/(stem+'.json')
            if not q.is_file():continue
            item=settings.read(q)
            if item.get('run_id')==p.stem and item.get('status')!='completed':
                return True
    return False

def all_completed(folder):
    out=[]
    for p in sorted(Path(folder).glob('*.json')):
        if not p.stem.isdecimal():continue
        try:
            m=settings.read(p)
            if m.get('status')=='completed' and (Path(folder)/m['image']).is_file():out.append(m)
        except (OSError,ValueError,KeyError):continue
    return out
