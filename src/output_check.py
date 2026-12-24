"""Read-only technical image checks; not an aesthetic or anatomy classifier."""
import private_png
import hashlib
import io
from pathlib import Path

def inspect_bytes(data,expected=None):
    from PIL import Image,ImageStat
    with Image.open(io.BytesIO(data)) as im:
        if im.format!='PNG':raise ValueError('PNG required')
        im.verify()
    with Image.open(io.BytesIO(data)) as im:
        im.load()
        size=im.size
        thumb=im.convert('RGBA');thumb.thumbnail((256,256))
        alpha=thumb.getchannel('A')
        rgb=thumb.convert('RGB')
        extrema=rgb.getextrema()
        flags=[]
        if expected and all(type(n)==int for n in expected) and tuple(expected)!=size:flags.append('size_mismatch')
        if alpha.getextrema()[1]==0:flags.append('fully_transparent')
        elif max(hi-lo for lo,hi in extrema)<=3:flags.append('nearly_uniform')
        return dict(size=list(size),flags=flags,sha256=hashlib.sha256(data).hexdigest())

def inspect(path,metadata):
    try:return inspect_bytes(private_png.read(path),(metadata.get('width'),metadata.get('height')))
    except (OSError,ValueError,SyntaxError) as e:return dict(flags=['unreadable'],error=str(e))

def scan(items):
    result=[];seen={}
    for p,m in items:
        q=inspect(p.parent/m['image'],m)
        digest=q.get('sha256')
        if digest and digest in seen:q['flags'].append('exact_duplicate')
        elif digest:seen[digest]=str(p)
        result.append((p,q))
    return result
