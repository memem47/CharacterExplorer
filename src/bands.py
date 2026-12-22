"""Named bands; keep integer genes compatible with existing records."""
def name(b):
    return b.get('name') or f"{b['min']}〜{b['max']}"

def validate(bands,minimum=0):
    if not isinstance(bands,list) or not bands:raise ValueError('段階定義が空です')
    seen=set()
    for b in bands:
        if type(b['min']) is not int or type(b['max']) is not int or not minimum<=b['min']<=b['max']<=100:raise ValueError('段階範囲が不正')
        n=name(b)
        if not isinstance(n,str) or not n.strip() or n in seen:raise ValueError('段階名の重複・欠落')
        seen.add(n)
    for i in range(minimum,101):
        if sum(b['min']<=i<=b['max'] for b in bands)!=1:raise ValueError('段階範囲の重複・欠落: '+str(i))

def find(bands,value):
    for b in bands:
        if isinstance(value,str) and name(b)==value:return b
        if type(value)==int and b['min']<=value<=b['max']:return b
    raise ValueError('不明な段階: '+str(value))

def chosen(s,bands):
    if s['mode']=='fixed':return [name(find(bands,s['value']))]
    if s['mode']!='random':raise ValueError('段階選択方式が不正')
    if 'candidates' in s:return list(dict.fromkeys(name(find(bands,v)) for v in s['candidates']))
    if type(s['min'])!=int or type(s['max'])!=int or not min(b['min'] for b in bands)<=s['min']<=s['max']<=100:raise ValueError('範囲が不正')
    return [name(b) for b in bands if b['max']>=s['min'] and b['min']<=s['max']]

def domains(s,bands,lo=None,hi=None):
    selected=[find(bands,k) for k in chosen(s,bands)]
    if not selected:raise ValueError('段階を選択してください')
    if lo is not None or hi is not None:
        l=min(b['min'] for b in selected) if lo is None else lo
        h=max(b['max'] for b in selected) if hi is None else hi
        if not min(b['min'] for b in bands)<=l<=h<=100:raise ValueError('Invalid range')
        return list(range(l,h+1))
    if s['mode']=='fixed' and type(s['value'])==int:return [s['value']]
    return [(b['min']+b['max'])//2 for b in selected]

def labels(bands):
    return {name(b):name(b)+' | '+', '.join(b.get('positive_add',[b.get('text','')])) for b in bands}
