"""Explicit deletion of a completed gallery PNG and its matching JSON."""
import uuid
from pathlib import Path
import engine
import settings
import record_lock
from paths import ROOT

def record_deleted(path,meta):
    """Keep only a deleted slot identifier in the run manifest, never the image metadata."""
    folder=path.parent
    run_id=meta.get('run_id')
    manifest=folder/'runs'/(str(run_id)+'.json') if run_id else folder/'experiment.json'
    if not manifest.is_file():return
    data=settings.read(manifest)
    if run_id and path.stem not in data.get('slots',[]):return
    if not run_id and not path.stem.isdecimal():return
    deleted=data.setdefault('deleted_slots',[])
    if path.stem not in deleted:
        deleted.append(path.stem)
        engine.save_json(manifest,data)

def delete_pair(path,root=ROOT):
    root=Path(root).resolve();raw=Path(path)
    if raw.is_symlink():raise ValueError('リンクは削除できません')
    path=raw.resolve()
    rel=path.relative_to(root)
    if len(rel.parts)<2 or rel.parts[0] not in ('images','profiles','experiments','derived','evolution') or path.suffix.lower()!='.json':
        raise ValueError('ギャラリーの生成記録のみ削除できます')
    with record_lock.hold(path.parent):
        meta=settings.read(path)
        name=meta.get('image')
        if meta.get('status')!='completed' or not isinstance(name,str) or name!=path.stem+'.png':
            raise ValueError('完成済みの同名PNG/JSONのみ削除できます')
        image=path.parent/name
        if image.is_symlink() or not image.is_file():raise ValueError('対応PNGがありません')
        # A completed record can also own an optional FaceDetailer original.
        originals=[image,path]
        before=meta.get('face_before')
        if before==path.stem+'.before.png':
            q=path.parent/before
            if q.is_symlink():raise ValueError('リンクは削除できません')
            if q.is_file():originals.append(q)
        # Rename all before unlinking, restoring the originals on failure.
        token='.delete-'+uuid.uuid4().hex
        staged=[]
        try:
            for n,q in enumerate(originals):
                tmp=path.parent/(token+str(n)+'.tmp')
                q.rename(tmp);staged.append((q,tmp))
            record_deleted(path,meta)
        except Exception:
            for q,tmp in reversed(staged):tmp.rename(q)
            raise
        warnings=[]
        for _,q in staged:
            try:q.unlink()
            except OSError as exc:warnings.append(str(q)+': '+str(exc))
        return warnings
