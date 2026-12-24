"""Character scene and carried props, independent of standalone assets."""
import re
DEFAULTS={'background':'白一色','equipment':'なし','effect':'なし','scene':'なし'}
ALIASES={'background':(('白一色','white','白背景','white_background'),('街中','city')),'equipment':(('なし','none','no_equipment'),),'effect':(('なし','none','no_effect'),)}
def migrate(c):
    for k,v in DEFAULTS.items():c.setdefault(k,{'mode':'fixed','value':v})
    return c
def validate(lib):
    for k in DEFAULTS:
        if k not in lib:continue
        choices=lib[k]
        if not isinstance(choices,dict) or not choices:raise ValueError(k+': empty definition')
        for name,rule in choices.items():
            if not isinstance(rule,dict) or set(rule)-{'positive_add','positive_remove','negative_add','negative_remove'}:raise ValueError(k+': invalid rule '+name)
            if any(not isinstance(v,list) or any(not isinstance(t,str) for t in v) for v in rule.values()):raise ValueError(k+': expected tag lists '+name)
def repair_defaults(c,lib):
    """Resolve renamed scene candidates without modifying prompt definitions.
    Retain valid selections. For a missing default prefer its known alias,
    otherwise use an existing first candidate and report the change.
    """
    migrate(c)
    changes=[]
    for k,default in DEFAULTS.items():
        if k not in lib or not lib[k]:continue
        sel=c[k]
        if sel.get('mode') not in ('fixed','random'):continue
        old=[sel.get('value')] if sel['mode']=='fixed' else sel.get('candidates',[])
        def resolve(v):
            if v in lib[k]:return v
            for group in ALIASES.get(k,()):
                if v in group:
                    return next((n for n in group if n in lib[k]),None)
            return None
        good=list(dict.fromkeys(n for v in old if (n:=resolve(v)) is not None))
        if not good and sel['mode']=='fixed' and old==[default]:
            good=[next(iter(lib[k]))]
        if good and good!=old:
            c[k]={'mode':'fixed','value':good[0]} if sel['mode']=='fixed' else {'mode':'random','candidates':good}
            changes.append(k+': '+str(old)+' → '+str(good))
    return changes

def background_tag(tag):
    # Remove exact generic studio/background directives, including weighted variants.
    s=tag.strip().lower()
    s=re.sub(r'^\((.*):[0-9.]+\)$',r'\1',s)
    return s in {'plain background','simple background','white background','plain white background','solid white background','pure white background','clean white background','isolated on white','white backdrop','studio background','studio-like clean white backdrop','seamless white studio backdrop','no background','blank background','transparent background','minimal background'}
def clear_background(pos,neg):
    pos[:]=[t for t in pos if not background_tag(t)]
    neg[:]=[t for t in neg if not background_tag(t)]
def equipment_allowed(a):
    return a is None or a.get('arms',0)>=2
