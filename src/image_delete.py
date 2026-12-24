"""Explicit deletion of a completed gallery PNG and its matching JSON."""
import uuid
from pathlib import Path
import engine
import settings
from paths import ROOT

def ensure_finished(path,meta):
    folder=path.parent
    run_id=meta.get('run_id')
    if run_id:
        manifest=folder/'runs'/(str(run_id)+'.json')
        if manifest.is_file():
            data=settings.read(manifest)
            if not data.get('planning_complete'):
                raise ValueError('計画作成中の画像は削除できません')
            for stem in data['slots']:
                q=folder/(stem+'.json')
                if q.is_file():
                    m=settings.read(q)
                    if m.get('run_id')==run_id and m.get('status')!='completed':
                        raise ValueError('再開待ちの生成計画に属する画像は削除できません')
            return
    # Legacy experiments: preserve any unfinished numbered plan.
    for q in folder.glob('*.json'):
        if q.stem.isdecimal():
            m=settings.read(q)
            if m.get('status')!='completed':
                raise ValueError('再開待ちの生成計画に属する画像は削除できません')

def delete_pair(path,root=ROOT):
    root=Path(root).resolve();raw=Path(path)
    if raw.is_symlink():raise ValueError('リンクは削除できません')
    path=raw.resolve()
    rel=path.relative_to(root)
    if len(rel.parts)<2 or rel.parts[0] not in ('images','profiles','experiments','derived','evolution') or path.suffix.lower()!='.json':
        raise ValueError('ギャラリーの生成記録のみ削除できます')
    with engine.run_lock(path.parent):
        meta=settings.read(path)
        name=meta.get('image')
        if meta.get('status')!='completed' or not isinstance(name,str) or name!=path.stem+'.png':
            raise ValueError('完成済みの同名PNG/JSONのみ削除できます')
        image=path.parent/name
        if image.is_symlink() or not image.is_file():raise ValueError('対応PNGがありません')
        ensure_finished(path,meta)
        # Rename both before unlinking so a failed second rename restores the PNG.
        token='.delete-'+uuid.uuid4().hex
        staged_image=path.parent/(token+'.png.tmp')
        staged_meta=path.parent/(token+'.json.tmp')
        image.rename(staged_image)
        try:path.rename(staged_meta)
        except OSError:
            staged_image.rename(image)
            raise
        # Both original paths are now removed. Report cleanup failures separately.
        warnings=[]
        for q in (staged_image,staged_meta):
            try:q.unlink()
            except OSError as exc:warnings.append(str(q)+': '+str(exc))
        return warnings
