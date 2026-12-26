"""Delete only a verified, locally transferred ComfyUI preview PNG."""
from pathlib import Path
from urllib.parse import urlsplit
import hashlib
import private_png

def policy(config):
    enabled=config.get('delete_comfy_temp',True)
    root=config.get('comfy_temp_dir','')
    if type(enabled) is not bool or not isinstance(root,str):
        raise ValueError('Invalid temporary image cleanup settings')
    return {'enabled':enabled,'directory':root.strip()}

def digest(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').digest()

def cleanup(server,meta,target,record,data):
    p=meta.get('temp_cleanup',{})
    if not p.get('enabled') or meta.get('api_workflow',{}).get('16',{}).get('class_type')!='PreviewImage':return 'disabled'
    image=meta.get('server_image',{})
    if image.get('type')!='temp':return 'not_temp'
    if urlsplit(server).hostname not in ('localhost','127.0.0.1','::1'):return 'remote_server'
    if not p.get('directory'):return 'directory_not_configured'
    root=Path(p['directory'])
    if not root.is_absolute() or root.name.lower()!='temp' or root.is_symlink() or not root.is_dir():return 'invalid_temp_directory'
    root=root.resolve()
    # PreviewImage normally writes a single basename in temp. No traversal or subdirectories.
    name=image.get('filename','')
    if not isinstance(name,str) or not name or any(ch in name for ch in ('/','\\',':')) or not name.lower().endswith('.png') or image.get('subfolder','')!='':return 'unsupported_path'
    source=root/name
    if source.is_symlink() or source.resolve().parent!=root:return 'unsafe_path'
    if not source.is_file():return 'already_missing'
    if source.samefile(target):return 'same_file'
    import json
    with record.open(encoding='utf-8-sig') as f:saved=json.load(f)
    if saved.get('status')!='completed' or saved.get('prompt_id')!=meta.get('prompt_id') or saved.get('server_image')!=image:return 'record_mismatch'
    expected=hashlib.sha256(data).digest()
    if hashlib.sha256(private_png.read(target)).digest()!=expected or digest(source)!=expected:return 'content_mismatch'
    source.unlink()
    return 'deleted'


def valid_directory(value):
    if not value:return False
    p=Path(value)
    return p.is_absolute() and p.name.lower()=='temp' and not p.is_symlink() and p.is_dir()

def detect(root):
    """Only recognize a unique existing standard ComfyUI installation."""
    import json
    root=Path(root).resolve()
    bases=[root.parent.parent,root.parent]
    try:
        launcher=Path(json.loads((root/'comfy_startup.json').read_text(encoding='utf-8-sig'))['launcher'])
        if launcher.is_absolute() and launcher.is_file():bases.insert(0,launcher.parent)
    except (OSError,ValueError,KeyError,TypeError):pass
    found=set()
    for base in bases:
        for p in (base,base/'ComfyUI'):
            if (p/'main.py').is_file() and valid_directory(str(p/'temp')):
                found.add(str((p/'temp').absolute()))
    return next(iter(found)) if len(found)==1 else ''

def resolved(config,root):
    p=policy(config)
    if p['enabled'] and not p['directory'] and urlsplit(config.get('server','')).hostname in ('localhost','127.0.0.1','::1'):
        config['comfy_temp_dir']=detect(root)
    return config

def historical(config,root,delete=False):
    """Scan completed records only. Never sweep unknown files or output."""
    import copy,collections,image_store,record_lock,engine
    counts=collections.Counter()
    p=policy(config)
    if not p['enabled'] or not valid_directory(p['directory']):raise ValueError('有効なtempフォルダを指定してください')
    server=config['server']
    if urlsplit(server).hostname not in ('localhost','127.0.0.1','::1'):raise ValueError('ローカルComfyUIのみ対応')
    with engine.run_lock(image_store.directory(root)):
        for record,m in image_store.catalog(root):
            image=m.get('server_image',{})
            if image.get('type')!='temp' or m.get('api_workflow',{}).get('16',{}).get('class_type')!='PreviewImage':continue
            name=image.get('filename','')
            if not isinstance(name,str) or not name or any(c in name for c in ('/','\\',':')) or not name.lower().endswith('.png') or image.get('subfolder','')!='':continue
            source=Path(p['directory'])/name
            if not source.is_file() or source.is_symlink():continue
            try:
                with record_lock.hold(record.parent):
                    target=record.parent/m['image']
                    data=private_png.read(target)
                    if source.samefile(target) or digest(source)!=hashlib.sha256(data).digest():
                        counts['content_mismatch']+=1;continue
                    if not delete:counts['eligible']+=1;continue
                    effective=copy.deepcopy(m);effective['temp_cleanup']=p
                    counts[cleanup(server,effective,target,record,data)]+=1
            except (OSError,ValueError,TypeError,KeyError):counts['error']+=1
    return dict(counts)
