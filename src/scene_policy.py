"""Data-driven prompt policy. Local overrides replace the complete JSON."""
import settings
from paths import ROOT

# Stable English policy IDs; existing GUI and saved scene labels are unchanged.
LABEL_IDS={"剣戟":"sword_duel","対峙":"confrontation","射撃":"shooting","撃破後":"aftermath","防御":"defense","共闘":"cooperation","会話":"conversation","救助":"rescue","休憩":"rest","追跡":"pursuit","顔アップ":"face_closeup","胸上":"chest_up","腰上":"waist_up","膝上":"knees_up","全身":"full_body","広め全身":"wide_full_body"}

def label_id(value):
    return LABEL_IDS.get(value,value)

def normalize_ids(data):
    import copy
    data=copy.deepcopy(data)
    if not isinstance(data,dict):return data
    def keys(mapping):
        if not isinstance(mapping,dict):return mapping
        return {label_id(k):v for k,v in mapping.items()}
    for field in ('full_interaction','legacy_interaction_replace'):
        if field in data:data[field]=keys(data[field])
    if isinstance(data.get('legacy_camera_defaults'),dict):
        data['legacy_camera_defaults']={k:keys(v) for k,v in data['legacy_camera_defaults'].items()}
    if isinstance(data.get('hand'),dict) and isinstance(data['hand'].get('normal'),dict):
        for field in ('interaction','camera_distance'):
            if isinstance(data['hand']['normal'].get(field),str):
                data['hand']['normal'][field]=label_id(data['hand']['normal'][field])
    return data

def load(root=ROOT):
    data=normalize_ids(settings.prompt_definition(root,'scene_policy'))
    # Reject missing or malformed policy fields rather than silently restoring tags.
    from paths import REPO
    standard=settings.read(REPO/'defaults'/'prompts'/'scene_policy.json')
    # Retired compatibility rule is ignored; framing axes are now independent.
    if isinstance(data,dict):
        data.pop('composition_replace',None)
        old=data.pop('adult_replace',None)
        if isinstance(data.get('legacy_trial'),dict) and 'adult_replace' not in data['legacy_trial']:
            data['legacy_trial']['adult_replace']=old if isinstance(old,dict) else standard['legacy_trial']['adult_replace']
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
