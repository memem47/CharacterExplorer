"""SDXL model profiles. Legacy anime path is unchanged."""
import copy
import settings
from paths import ROOT,REPO

DEFAULT='anime'

def load(root=ROOT):
    # Retired model definitions in local/ must not reactivate new generation.
    return {'anime': settings.read(REPO/'defaults/prompts/model_profiles.json')['anime']}

def profile(s,root=ROOT):
    key=DEFAULT
    data=load(root)
    return key,data[key]

def styles(original,key,data):
    return original if key==DEFAULT else data[key]['styles']

def library(lib,key,data):
    out=copy.deepcopy(lib)
    out['style']=styles(out['style'],key,data)
    if key!=DEFAULT:
        rule=data[key]
        for name in ('base','single_base','image_quality'):
            for axis in ('positive','negative'):
                out[name][axis]=[t for t in out[name][axis] if t.casefold() not in {x.casefold() for x in rule.get(axis+'_remove',[])}]
    return out

def configure(w,c,key,rule):
    if key==DEFAULT:return
    w['17']['inputs']['ckpt_name']=rule['checkpoint']
    w['14']['inputs'].update(sampler_name=rule['sampler_name'],scheduler=rule['scheduler'])
    c.update(cfg=[rule['cfg']],steps=[rule['steps']])

def available(server,checkpoint):
    import engine
    info=engine.request(server,'/object_info/CheckpointLoaderSimple')
    names=info['CheckpointLoaderSimple']['input']['required']['ckpt_name'][0]
    if checkpoint not in names:raise ValueError('ComfyUI checkpoint not found: '+checkpoint)
