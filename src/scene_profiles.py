"""Named SceneExplorer selections; independent of character profiles and image storage."""
import copy
from pathlib import Path
import engine
import settings
import profiles
import scene_explorer as se
from paths import ROOT

def directory(root=ROOT):
    return Path(root)/'scene_profiles'

def path_for(name,root=ROOT):
    return directory(root)/(profiles.name_key(name)+'.json')

def listing(root=ROOT):
    names=[]
    for p in directory(root).glob('*.json'):
        try:
            name=settings.read(p)['name']
            if isinstance(name,str) and p==path_for(name,root):names.append(name)
        except (OSError,ValueError,KeyError,TypeError,AttributeError):continue
    return sorted(names,key=str.casefold)

def save(name,state,lib,root=ROOT):
    name=name.strip();p=path_for(name,root)
    repaired,_=reconcile(state,lib,root)
    se.validate(repaired,lib)
    if p.exists() and settings.read(p)['name']!=name:raise ValueError('同名設定が存在します（大文字小文字を区別しません）')
    engine.save_json(p,{'name':name,'version':1,'settings':repaired})
    return p

def reconcile(raw,lib,root=ROOT):
    if not isinstance(raw,dict):raise ValueError('設定データはJSONオブジェクトが必要です')
    original=raw
    raw=se.scene_framing.migrate(raw,lib)
    default=se.sample_state(lib,root=root)
    default.update(model_profile='anime',compare_n=10,check_n=1,hand_distance='腰上')
    # Whitelist current state fields. Keep hidden first/third settings, not obsolete keys.
    state=copy.deepcopy(default);changes=['旧構図を角度・配置・距離に移行'] if raw!=original else []
    for k in default:
        if k not in raw:
            changes.append(k+': 初期値を補完');continue
        v=raw[k];d=default[k]
        if k in se.AXES or k=='single_settings':
            state[k]=copy.deepcopy(v);continue
        if k in ('camera_distance','shot_mode'):
            state[k]=copy.deepcopy(v);continue
        if k in ('width','height','quality'):
            if isinstance(v,type(d)):state[k]=v
            continue
        if k in ('count','compare_n','check_n'):
            try:
                if isinstance(v,bool) or not isinstance(v,(int,str)):raise ValueError()
                n=int(v)
                if not 1<=n<=(10000 if k=='count' else 100):raise ValueError()
                state[k]=n
            except (ValueError,TypeError):changes.append(k+': 初期値に復旧')
        elif k=='seed':
            if isinstance(v,(str,int)) and not isinstance(v,bool):
                try:
                    if v!='':int(v)
                    state[k]=str(v)
                except ValueError:changes.append(k+': 初期値に復旧')
        elif isinstance(v,type(d)):state[k]=v
        else:changes.append(k+': 初期値に復旧')
    for k in raw.keys()-default.keys():changes.append(k+': 廃止項目を除外')
    if state['hand_distance'] not in ('腰上','全身'):state['hand_distance']='腰上';changes.append('hand_distance: 初期値に復旧')
    for k in se.AXES:
        if not isinstance(state[k],list):state[k]=[]
        state[k]=[v for v in state[k] if isinstance(v,str)]
    before=copy.deepcopy(state)
    state=se.normalize_state(state,lib,default)
    for k in se.AXES+('shot_mode','camera_distance','width','height','quality','model_profile'):
        if state[k]!=before[k]:changes.append(k+': 現行定義に復旧')
    old=raw.get('single_settings',{})
    if not isinstance(old,dict):old={}
    for k in old.keys()-state['single_settings'].keys():changes.append('single_settings.'+k+': 廃止項目を除外')
    for k,v in state['single_settings'].items():
        if old.get(k)!=v:changes.append('single_settings.'+k+': 候補・初期値を復旧')
    names=set(profiles.listing(root))
    for role in ('a','b'):
        key=role+'_profile'
        if state[key] and state[key] not in names:
            state[key]='';changes.append(key+': 存在しない人物設定を解除')
        if not state[key] and not state[role].strip() and not se.camera.face_only(state):
            state[role]=default[role] or 'adult character';changes.append(role+': 初期値を補完')
    return state,list(dict.fromkeys(changes))

def load(name,lib,root=ROOT):
    data=settings.read(path_for(name,root))
    if data['name']!=name:raise ValueError('設定名が一致しません')
    state,changes=reconcile(data['settings'],lib,root)
    se.validate(state,lib)
    return state,changes
