"""Character scene and carried props, independent of standalone assets."""
import re
DEFAULTS={'background':'白一色','equipment':'なし'}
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
        if DEFAULTS[k] not in choices:raise ValueError(k+': default missing '+DEFAULTS[k])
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
