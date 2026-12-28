"""Separate solo style-study fidelity review; unknown is not pass."""
from pathlib import Path
import engine,record_lock
from paths import ROOT

ITEMS={'person_count':'人物数（1人）','framing':'指定された撮影範囲','anatomy':'見える身体・顔の構造','appearance':'指定外見・衣装の再現'}
EXTRA={'background':'白背景の忠実性','effects':'不要なエフェクトがない'}
STATES=('unknown','ok','bad')
def items(experiment):
    if experiment==19:return {**ITEMS,**EXTRA,'pose':'指定姿勢の再現','grounding':'両足の接地（浮遊なし）'}
    return {**ITEMS,**EXTRA} if experiment in (12,13,14,15,16,17,18,19,20) else ITEMS

def normalize(values,experiment=10):
    values=values if isinstance(values,dict) else {}
    return {k:values.get(k) if values.get(k) in STATES else 'unknown' for k in items(experiment)}

def save(path,values,root=ROOT):
    p=Path(path).resolve();p.relative_to(Path(root).resolve())
    with record_lock.hold(p.parent):
        m=engine.load_json(p)
        if m.get('study_experiment') not in (10,11,12,13,14,15,16,17,18,19,20) or m.get('status')!='completed' or not (p.parent/m['image']).is_file():
            raise ValueError('対応する実験の完成済み画像のみ評価できます')
        m['study_structure_review']=normalize(values,m.get('study_experiment'))
        engine.save_json(p,m)
    return m

def summary(rows):
    import statistics
    available=[r for r in rows if r.get('available')]
    experiment=19 if any(r.get('study_experiment')==19 for r in rows) else 12 if any(r.get('genes',{}).get('study_character_index') for r in rows) else 10
    keys=items(experiment)
    assessed=[(r,normalize(r.get('study_structure_review'),experiment)) for r in available]
    def metric(keys):
        bad=sum(any(v[k]=='bad' for k in keys) for _,v in assessed)
        ok=sum(all(v[k]=='ok' for k in keys) for _,v in assessed)
        return dict(ok=ok,bad=bad,unknown=len(assessed)-ok-bad)
    valid=[r['rating'] for r,v in assessed if all(x=='ok' for x in v.values()) and r.get('rating') in (1,2,3,4,5)]
    return dict(items={k:metric((k,)) for k in keys},overall=metric(tuple(keys)),normal_rated=len(valid),mean_normal_preference=statistics.mean(valid) if valid else None)
