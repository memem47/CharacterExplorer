"""Optional manual three-state review; unreviewed is never counted as normal."""
from pathlib import Path
import engine
import record_lock
from paths import ROOT

ITEMS={'fingers':'指の増殖・欠落・融合','hand_shape':'手の形状異常','missing_hand':'手・腕の消失','grip':'剣を握っていない','fusion':'手と剣の融合','ownership':'剣の本数・持ち主の異常'}
STATES=('unknown','ok','bad')

def normalize(value):
    if not isinstance(value,dict):value={}
    return {k:value.get(k) if value.get(k) in STATES else 'unknown' for k in ITEMS}

def save(path,values,root=ROOT):
    p=Path(path).resolve();p.relative_to(Path(root).resolve())
    with record_lock.hold(p.parent):
        m=engine.load_json(p)
        if m.get('status')!='completed' or not (p.parent/m['image']).is_file():raise ValueError('完成済み画像のみ評価できます')
        m['structure_review']=normalize(values);engine.save_json(p,m)
    return m

def summary(rows):
    available=[r for r in rows if r.get('available')]
    assessed=[(r,normalize(r.get('structure_review'))) for r in available]
    def metric(keys):
        # A known defect is failure even when another item is unobservable.
        bad=sum(any(v[k]=='bad' for k in keys) for _,v in assessed)
        ok=sum(all(v[k]=='ok' for k in keys) for _,v in assessed)
        return {'ok':ok,'bad':bad,'unknown':len(assessed)-ok-bad,'rate':ok/(ok+bad) if ok+bad else None}
    complete=metric(tuple(ITEMS))
    usable=sum(r.get('rating') in (4,5) and all(v[k]=='ok' for k in ITEMS) for r,v in assessed)
    known=sum(r.get('rating') in (1,2,3,4,5) and ('bad' in v.values() or all(x=='ok' for x in v.values())) for r,v in assessed)
    return {'items':{k:metric((k,)) for k in ITEMS},'hands':metric(('fingers','hand_shape','missing_hand')),'grip':metric(('grip','fusion','ownership')),'structure':complete,'usable':{'ok':usable,'evaluated':known,'rate':usable/known if known else None}}
