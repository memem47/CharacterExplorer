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
