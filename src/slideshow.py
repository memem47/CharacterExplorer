"""Full-screen review of a snapshot of the filtered gallery. Optional gallery-only permanent deletion."""
import tkinter as tk
from tkinter import ttk,messagebox
from pathlib import Path
import settings
import engine
import record_lock

def next_index(index,count,delta=1):
    return (index+delta)%count if count else 0

def mark(path,value):
    path=Path(path)
    with record_lock.hold(path.parent):
        meta=settings.read(path)
        if meta.get('status')!='completed' or not (path.parent/meta['image']).is_file():
            raise ValueError('完成画像のみ指定できます')
        meta['discard_candidate']=bool(value)
        engine.save_json(path,meta)
        return meta


def open_viewer(parent,items,start,rate,on_close,provider=None,on_change=None,on_delete=None):
    """Use the standalone review implementation with the gallery's current scope."""
    from image_review import open_review
    if not items:return None
    def images(rows):
        return [(p.parent/m['image']).resolve() for p,m in rows]
    paths=images(items)
    initial=paths[max(0,min(start,len(paths)-1))]
    return open_review(parent,initial,lambda:images(provider()) if provider is not None else paths,on_close,on_change=on_change,on_delete=on_delete)
