"""Independent multi-select finishing details; sampled list is a single inheritable gene."""
import copy
LABELS={'face_detail':'顔','hair_detail':'髪','eye_detail':'瞳','costume_detail':'衣装','mechanical_detail':'機械','weathering':'使用感','accessory_detail':'小物'}
KEY='details'
def defaults():return {'mode':'none','selected':{},'max_count':2}
def validate_definitions(lib):
    for k in LABELS:
        if k not in lib:continue
        if not isinstance(lib[k],dict):raise ValueError(k+': JSON object required')
        for n,r in lib[k].items():
            if not isinstance(r,dict) or not isinstance(r.get('positive_add',[]),list) or not all(isinstance(t,str) and t.strip() for t in r.get('positive_add',[])):raise ValueError(k+'/'+n+': invalid positive_add')
            if set(r)-{'positive_add','exclusive_group'}:raise ValueError(k+'/'+n+': details support positive_add and exclusive_group only')
            if 'exclusive_group' in r and not isinstance(r['exclusive_group'],str):raise ValueError(k+'/'+n+': invalid exclusive_group')
def candidates(config,lib):
    s=config.get(KEY,defaults());mode=s.get('mode','none');limit=s.get('max_count',2)
    if mode not in ('none','fixed','random') or type(limit)!=int or not 0<=limit<=20:raise ValueError('ディテール: mode / max_count が不正')
    selected=s.get('selected',{})
    if not isinstance(selected,dict) or set(selected)-set(LABELS):raise ValueError('ディテール: selected が不正')
    result=[]
    for k in LABELS:
        names=selected.get(k,[])
        if not isinstance(names,list) or any(not isinstance(n,str) or n not in lib.get(k,{}) for n in names):raise ValueError('ディテール候補が不正: '+k)
        result.extend([k,n] for n in dict.fromkeys(names))
    if mode=='fixed' and not compatible(result,lib):raise ValueError('ディテール: 排他的な候補が同時に固定されています')
    return mode,result,limit
def compatible(pairs,lib):
    groups=set()
    for k,n in pairs:
        group=lib[k][n].get('exclusive_group')
        if group:
            token=(k,group)
            if token in groups:return False
            groups.add(token)
    return True
def sample(config,lib,rng):
    mode,pool,limit=candidates(config,lib)
    if mode=='none':return []
    if mode=='fixed':return pool
    count=rng.randint(0,min(limit,len(pool)));result=[]
    for pair in rng.sample(pool,len(pool)) if count else []:
        if compatible(result+[pair],lib):result.append(pair)
        if len(result)==count:break
    return sorted(result,key=pool.index)
def inherit(value,config,lib):
    mode,pool,limit=candidates(config,lib)
    if mode!='random' or not isinstance(value,list) or len(value)>limit:return None
    if any(not isinstance(x,list) or len(x)!=2 or x not in pool for x in value):return None
    if len({tuple(x) for x in value})!=len(value) or not compatible(value,lib):return None
    return sorted(copy.deepcopy(value),key=pool.index)
def reconcile(config,lib):
    s=copy.deepcopy(config.get(KEY,defaults()));changes=[]
    for k,names in s.get('selected',{}).items():
        good=[n for n in names if n in lib.get(k,{})]
        if good!=names:s['selected'][k]=good;changes.append('details.'+k+': '+str(names)+' → '+str(good))
    config[KEY]=s
    return changes
def applicable(k,a,g):
    if a and a['form']!='cyborg':return k in ('mechanical_detail','weathering')
    if g.get('clothing_mode') in ('simple','detailed') and k in ('costume_detail','accessory_detail','weathering'):return False
    if a and a.get('mech_head')==100 and k in ('face_detail','hair_detail','eye_detail'):return False
    if g.get('outfit')=='base_suit' and k in ('costume_detail','accessory_detail','weathering'):return False
    if k=='mechanical_detail' and a is None and g.get('mechanical') in ('なし','極小機械化',0):return False
    if k=='mechanical_detail' and a and not any((a.get(n) or 0)>0 for n in a if n.startswith('mech_')):return False
    return True
def applied(g,lib,a):
    for pair in g.get(KEY,[]):
        k,n=pair
        if k in LABELS and n in lib.get(k,{}) and applicable(k,a,g):yield k,n,lib[k][n]
