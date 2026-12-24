"""Reversible PNG wrapper, not encryption. Never writes decoded temporary files."""
import base64
import hashlib
import io
import os
import tempfile
from pathlib import Path

PNG=b'\x89PNG\r\n\x1a\n'
MAGIC=b'CEPNG01\x00'

def pack(data):
    if data.startswith(MAGIC):
        unpack(data)
        return data
    if not data.startswith(PNG):raise ValueError('PNG required')
    return MAGIC+hashlib.sha256(data).digest()+data[8:]

def unpack(data):
    if data.startswith(PNG):return data
    if not data.startswith(MAGIC) or len(data)<40:raise ValueError('Unknown PNG format')
    raw=PNG+data[40:]
    if hashlib.sha256(raw).digest()!=data[8:40]:raise ValueError('Image checksum mismatch')
    return raw

def read(path):
    return unpack(Path(path).read_bytes())

def open_image(path):
    from PIL import Image
    p=Path(path)
    if p.suffix.lower()=='.png':return Image.open(io.BytesIO(read(p)))
    return Image.open(p)

def tk_data(path):
    return base64.b64encode(read(path)).decode('ascii')

def convert(path,protect):
    """Atomically replace one file, verifying the exact PNG bytes first."""
    path=Path(path)
    if path.is_symlink():raise ValueError('Symlink not supported')
    original=path.read_bytes()
    raw=unpack(original)
    target=pack(raw) if protect else raw
    if target==original:return False
    from PIL import Image
    with Image.open(io.BytesIO(raw)) as im:
        if im.format!='PNG':raise ValueError('PNG required')
        im.verify()
    stat=path.stat()
    fd,name=tempfile.mkstemp(prefix='.cepng-',suffix='.tmp',dir=path.parent)
    try:
        with os.fdopen(fd,'wb') as out:
            out.write(target);out.flush();os.fsync(out.fileno())
        if unpack(Path(name).read_bytes())!=raw:raise ValueError('Verification failed')
        if path.read_bytes()!=original:raise ValueError('File changed during conversion')
        os.utime(name,ns=(stat.st_atime_ns,stat.st_mtime_ns))
        os.replace(name,path)
    finally:Path(name).unlink(missing_ok=True)
    return True
