"""Data-driven prompt policy. Local overrides replace the complete JSON."""
import settings
from paths import ROOT

def load(root=ROOT):
    data=settings.prompt_definition(root,'scene_policy')
    # Reject missing or malformed policy fields rather than silently restoring tags.
    from paths import REPO
    standard=settings.read(REPO/'defaults'/'prompts'/'scene_policy.json')
    def check(value,example,path):
        if type(value) is not type(example):raise ValueError('scene_policy.json: '+path)
        if isinstance(example,dict):
            # Replacement maps may be empty or contain different keys.
            if path.split('.')[-1] in ('adult_replace','full_interaction','legacy_interaction_replace','aliases'):
                if not all(isinstance(k,str) and isinstance(v,(str,dict)) for k,v in value.items()):raise ValueError('scene_policy.json: '+path)
                return
            for k,v in example.items():
                if k not in value:raise ValueError('scene_policy.json: missing '+path+'.'+k)
                check(value[k],v,path+'.'+k)
        elif isinstance(example,list):
            if any(not isinstance(t,str) for t in value):raise ValueError('scene_policy.json: '+path)
    check(data,standard,'policy')
    return data
