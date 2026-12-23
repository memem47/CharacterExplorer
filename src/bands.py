"""Named bands, with optional automatically assigned legacy numeric ranges."""
import json
from pathlib import Path
_LEGACY=json.loads((Path(__file__).resolve().parents[1]/'defaults/legacy_bands.json').read_text(encoding='utf-8'))

def name(b):
    return b.get('name') or f"{b['min']}〜{b['max']}"

def ranges(definitions,minimum=0,endpoints=False):
    if not isinstance(definitions,list) or not definitions:raise ValueError('段階定義が空です')
    if any('min' in b or 'max' in b for b in definitions):
        if not all('min' in b and 'max' in b for b in definitions):raise ValueError('min/maxは全段階で指定するか全段階で省略してください')
        return definitions
    names=[b.get('name') for b in definitions]
    if any(not isinstance(n,str) or not n.strip() for n in names) or len(set(names))!=len(names):raise ValueError('段階名の重複・欠落')
    if not endpoints:
        for old in _LEGACY.values():
            if names==[b['name'] for b in old] and old[0]['min']==minimum:
                return [dict(b,min=o['min'],max=o['max']) for b,o in zip(definitions,old)]
    n=len(definitions);total=101-minimum
    if n>total:raise ValueError('段階数が多すぎます')
    if endpoints:
        if n<3:raise ValueError('部位機械度は生体・中間・完全機械の3段階以上が必要です')
        spans=[(0,0)]+[(1+i*99//(n-2),(i+1)*99//(n-2)) for i in range(n-2)]+[(100,100)]
    else:spans=[(minimum+i*total//n,minimum+(i+1)*total//n-1) for i in range(n)]
    return [dict(b,min=l,max=h) for b,(l,h) in zip(definitions,spans)]

def validate(definitions,minimum=0,endpoints=False):
    seen=set()
    for b in ranges(definitions,minimum,endpoints):
        if type(b['min']) is not int or type(b['max']) is not int or not minimum<=b['min']<=b['max']<=100:raise ValueError('段階範囲が不正')
        n=name(b)
        if not isinstance(n,str) or not n.strip() or n in seen:raise ValueError('段階名の重複・欠落')
        seen.add(n)
    for i in range(minimum,101):
        if sum(b['min']<=i<=b['max'] for b in ranges(definitions,minimum,endpoints))!=1:raise ValueError('段階範囲の重複・欠落: '+str(i))

def find(definitions,value,minimum=0,endpoints=False):
    for b in ranges(definitions,minimum,endpoints):
        if isinstance(value,str) and (name(b)==value or value in b.get('aliases',[])):return b
        if type(value)==int and b['min']<=value<=b['max']:return b
    raise ValueError('不明な段階: '+str(value))

def chosen(s,definitions,minimum=0,endpoints=False):
    b=ranges(definitions,minimum,endpoints)
    if s['mode']=='fixed':return [name(find(b,s['value']))]
    if s['mode']!='random':raise ValueError('段階選択方式が不正')
    if 'candidates' in s:return list(dict.fromkeys(name(find(b,v)) for v in s['candidates']))
    if type(s['min'])!=int or type(s['max'])!=int or not min(x['min'] for x in b)<=s['min']<=s['max']<=100:raise ValueError('範囲が不正')
    return [name(x) for x in b if x['max']>=s['min'] and x['min']<=s['max']]

def domains(s,definitions,lo=None,hi=None,minimum=0,endpoints=False,named=False):
    b=ranges(definitions,minimum,endpoints)
    selected=[find(b,k) for k in chosen(s,b)]
    if not selected:raise ValueError('段階を選択してください')
    if lo is not None or hi is not None:
        l=min(x['min'] for x in selected) if lo is None else lo
        h=max(x['max'] for x in selected) if hi is None else hi
        if not minimum<=l<=h<=100:raise ValueError('Invalid range')
        return list(range(l,h+1))
    if named:return [name(x) for x in selected]
    if s['mode']=='fixed' and type(s['value'])==int:return [s['value']]
    return [(x['min']+x['max'])//2 for x in selected]

def labels(definitions):
    return {name(b):name(b)+' | '+', '.join(b.get('positive_add',[b.get('text','')])) for b in definitions}

def mechanical_minimum(definitions):
    # Keep explicitly customized legacy definitions that begin at 1 usable.
    if all('min' in b and 'max' in b for b in definitions):
        return min(b['min'] for b in definitions)
    return 0 if any(b.get('name')=='なし' for b in definitions) else 1

def upgrade_mechanical(definitions,standard):
    """Non-destructive migration of the original three named levels."""
    if not isinstance(definitions,list) or not all(isinstance(b,dict) for b in definitions):
        return definitions
    old=_LEGACY['mechanical']
    if [name(b) for b in definitions]!=[b['name'] for b in old]:return definitions
    additions=[dict(b) for b in standard if b.get('name') in ('なし','極小機械化')]
    if len(additions)!=2:return definitions
    if any('min' in b or 'max' in b for b in definitions):
        if any(b.get('min')!=o['min'] or b.get('max')!=o['max'] for b,o in zip(definitions,old)):
            return definitions
        additions=[dict(b,min=o['min'],max=o['max']) for b,o in zip(additions,_LEGACY['mechanical_v2'])]
        definitions=[dict(b,min=o['min'],max=o['max']) for b,o in zip(definitions,_LEGACY['mechanical_v2'][2:])]
    return additions+definitions
