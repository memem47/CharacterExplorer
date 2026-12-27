"""SDXL model profiles. Legacy anime path is unchanged."""
import copy
import settings
from paths import ROOT,REPO

DEFAULT='anime'

def load(root=ROOT):
    local=settings.prompt_definition(root,'model_profiles')
    data={**settings.read(REPO/'defaults/prompts/model_profiles.json'),**local}
    if not isinstance(data,dict) or DEFAULT not in data or 'real' not in data:
        raise ValueError('model_profiles.json: anime and real required')
    for k,v in data.items():
        if not isinstance(v,dict) or not isinstance(v.get('label'),str) or type(v.get('steps'))!=int or not 1<=v['steps']<=100 or type(v.get('cfg')) not in (int,float) or not 1<=v['cfg']<=20:
            raise ValueError('Invalid model profile: '+k)
        if k!=DEFAULT and (not isinstance(v.get('checkpoint'),str) or not v['checkpoint'].endswith('.safetensors') or not isinstance(v.get('styles'),dict) or not v['styles']):
            raise ValueError('Invalid checkpoint/styles: '+k)
    return data

def profile(s,root=ROOT):
    key=s.get('model_profile',DEFAULT)
    data=load(root)
    if key not in data:raise ValueError('Unknown model profile: '+str(key))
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
