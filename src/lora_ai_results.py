"""Validate review results against the private export map before use."""
import json, hashlib, math, re
from pathlib import Path
import lora_dataset as ds
import private_png
from paths import ROOT

def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))

def resolve(result,character,root=ROOT):
    root=Path(root).resolve()
    eid=result.get('export_id','')
    if not isinstance(eid,str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,120}',eid):
        raise ValueError('export_id が不正です')
    mapping=read(root/'lora_ai_exports'/eid/'local_mapping.json')
    if mapping['export_id']!=eid or mapping['character']!=character:
        raise ValueError('出力IDまたはキャラクターが一致しません')
    source=mapping['images']; rows=result['images']; groups=result['groups']
    ids=[r['id'] for r in rows]
    if len(ids)!=len(set(ids)) or set(ids)!=set(source):raise ValueError('画像IDの欠落・重複・不一致')
    by_id={r['id']:r for r in rows}; membership={}; group_ids=set()
    for g in groups:
        key=g['id']; members=g['image_ids']
        if not isinstance(key,str) or not key or key in group_ids or not members or g['representative_id'] not in members:
            raise ValueError('グループ定義が不正です')
        group_ids.add(key)
        for member in members:
            if member not in by_id or member in membership:raise ValueError('グループ所属が不正です')
            membership[member]=key
    current={str(p.resolve()):m for p,m in ds.candidates(character,root)}
    resolved=[]
    for r in rows:
        key=r['id']; item=source[key]
        if r.get('group_id')!=membership.get(key):raise ValueError('グループ所属が一致しません: '+key)
        for field in ('identity_score','quality_score'):
            n=r.get(field)
            if n is not None and (type(n) not in (int,float) or not math.isfinite(n) or not 0<=n<=5):raise ValueError('スコアが不正です')
        if type(r.get('recommended')) is not bool:raise ValueError('recommended が不正です')
        for field in ('reason','corrected_caption'):
            if r.get(field) is not None and not isinstance(r[field],str):raise ValueError('文字列が不正です')
        p=(root/item['record']).resolve(); image=(root/item['source']).resolve()
        if not p.is_relative_to(root) or not image.is_relative_to(root) or str(p) not in current:raise ValueError('元候補が存在しません: '+key)
        m=current[str(p)]
        if image!=(p.parent/m['image']).resolve() or hashlib.sha256(private_png.read(image)).hexdigest()!=item['sha256']:
            raise ValueError('元画像が変更されています: '+key)
        resolved.append({**r,'path':str(p),'image':image,'meta':m})
    return resolved

def adopt(character,rows,root=ROOT,replace=False):
    chosen={} if replace else ds.load_selection(character,root)
    for r in rows:
        caption=(r.get('corrected_caption') or r['meta']['genes'].get('training_caption','')).strip()
        if not caption:raise ValueError('キャプションが空です: '+r['id'])
        chosen[r['path']]=caption
    ds.save_selection(character,chosen,root)
    return len(chosen)
