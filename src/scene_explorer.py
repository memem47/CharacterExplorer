"""SceneExplorer: independent two-character scene planner using shared generation engine."""
import argparse
import copy
import random
import secrets
from pathlib import Path
import engine
import explorer
import settings
import profiles
import bands
import quality
import image_store
import image_quality
import scene_prompt_trial as trial
import scene_camera as camera
import scene_single as single
import scene_hand_trial as hand_trial
import scene_policy
import scene_framing
import model_profiles
from paths import ROOT,workflow_path

SCENE_SIZE=(1536,1024)

AXES=('interaction','composition','background','lighting','style','camera_angle')
APPEARANCE=('gender','age','hairstyle','haircolor','skincolor','eyecolor','outfit','exposure','color','material','mechanical')
STYLE_ALIASES={'アニメ':'アニメ・セル画','半写実':'半写実・コンセプトアート','写実':'リアル・写実イラスト','漫画':'漫画・力強いペンタッチ','絵画':'幻想・精密絵画'}
SHARED={'background':'background','style':'render_style'}

def definitions(root=ROOT):
    lib=copy.deepcopy(settings.prompt_definition(root,'scene_explorer'))
    for axis,key in SHARED.items():
        shared=settings.prompt_definition(root,key)
        # Shared files are authoritative; obsolete scene-specific copies are ignored.
        lib[axis]=shared
    base=settings.prompt_definition(root,'scene_base')
    if not isinstance(base,dict) or any(not isinstance(base.get(k),list) or any(not isinstance(t,str) or not t.strip() for t in base[k]) for k in ('positive','negative')):
        raise ValueError('scene_base.json: expected positive/negative tag lists')
    lib['framing']=scene_framing.load(lib,Path(root))
    for axis in ('camera_angle','composition'):lib[axis]=lib['framing'][axis]
    lib['base']=base
    lib['policy']=scene_policy.load(root)
    lib['camera']=camera.validate_definition(settings.prompt_definition(root,'scene_camera'),lib['policy'])
    lib['single_base']=settings.prompt_definition(root,'base')
    if any(not isinstance(lib['single_base'].get(k),list) or any(not isinstance(t,str) for t in lib['single_base'][k]) for k in ('positive','negative')):raise ValueError('base.json: expected tag lists')
    lib['single_rules']=explorer.load_definitions(root)
    portrait=settings.prompt_definition(root,'scene_portrait')
    for key in single.PORTRAIT_LABELS:
        rules=portrait.get(key)
        if not isinstance(rules,dict) or not rules or any(not isinstance(v,dict) or any(not isinstance(tags,list) or any(not isinstance(t,str) for t in tags) for tags in v.values()) or set(v)-{'positive_add','positive_remove','negative_add','negative_remove'} for v in rules.values()):raise ValueError('scene_portrait.json: '+key)
        lib['single_rules'][key]=rules
    facial=settings.prompt_definition(root,'scene_facial_features')
    for key in single.FACIAL_LABELS:
        rules=facial.get(key)
        if not isinstance(rules,dict) or not rules or any(not isinstance(v,dict) or any(not isinstance(tags,list) or any(not isinstance(t,str) for t in tags) for tags in v.values()) or set(v)-{'positive_add','positive_remove','negative_add','negative_remove'} for v in rules.values()):
            raise ValueError('scene_facial_features.json: '+key)
        # Keep existing shared face choices and user overrides; new axes are scene-only.
        lib['single_rules'][key]={**rules,**lib['single_rules'].get(key,{})} if key=='face' else rules
    actions=settings.prompt_definition(root,'scene_first_person_actions')
    if not isinstance(actions,dict) or not actions:
        raise ValueError('scene_first_person_actions.json: expected action definitions')
    for key,rule in actions.items():
        if not isinstance(rule,dict) or set(rule)-{'label','positive_add','positive_remove','negative_add','negative_remove'} or not isinstance(rule.get('label',key),str) or any(not isinstance(v,list) or any(not isinstance(t,str) or not t.strip() for t in v) for k,v in rule.items() if k!='label'):
            raise ValueError('scene_first_person_actions.json: '+key)
    lib['single_rules']['first_person_action']=actions
    lib['model_profiles']=model_profiles.load(root)
    lib['image_quality']=image_quality.validate(settings.prompt_definition(root,'image_quality'))
    # Migrate only the exact obsolete default in memory; preserve custom local text.
    for key,text in lib['interaction'].items():
        replacements=lib['policy']['legacy_interaction_replace'].get(scene_policy.label_id(key),{})
        lib['interaction'][key]=replacements.get(text,text)
    for axis in AXES:
        choices=lib.get(axis)
        if not isinstance(choices,dict) or not choices:raise ValueError('Invalid scene definition: '+axis)
        for v in choices.values():
            if axis in SHARED:
                if not isinstance(v,dict) or any(not isinstance(v.get(k,[]),list) or any(not isinstance(t,str) for t in v.get(k,[])) for k in ('positive_add','positive_remove','negative_add','negative_remove')):
                    raise ValueError('Invalid shared rule: '+axis)
            elif not isinstance(v,str) or (axis not in ('composition','camera_angle') and not v.strip()):raise ValueError('Invalid scene definition: '+axis)
    return lib

def presets(root=ROOT):
    data=settings.prompt_definition(root,'scene_presets')
    if not isinstance(data,dict) or not isinstance(data.get('presets'),dict) or not data['presets'] or data.get('default') not in data['presets']:
        raise ValueError('scene_presets.json: invalid default or presets')
    required={'a','b','a_profile','b_profile','a_extra','b_extra','count','seed','width','height','quality','negative_extra',*(k for k in AXES if k!='camera_angle')}
    for name,state in data['presets'].items():
        if not isinstance(state,dict) or not required.issubset(state):raise ValueError('scene_presets.json: incomplete preset '+name)
    return data

def normalize_state(s,lib,fallback=None):
    fallback=fallback or {}
    s=copy.deepcopy(s)
    s['model_profile']=s.get('model_profile','anime')
    if s['model_profile'] not in lib['model_profiles']:s['model_profile']='anime'
    lib=model_profiles.library(lib,s['model_profile'],lib['model_profiles'])
    s=scene_framing.migrate(s,lib)
    for key in ('face_enabled','face_denoise','face_model'):s.pop(key,None)
    for axis in AXES:
        vals=s.get(axis,[])
        if axis=='style':vals=[v if v in lib[axis] else STYLE_ALIASES.get(v,v) for v in vals]
        valid=list(dict.fromkeys(v for v in vals if v in lib[axis]))
        s[axis]=valid or [v for v in fallback.get(axis,[]) if v in lib[axis]] or [next(iter(lib[axis]))]
    s['single_settings']=single.normalize(s.get('single_settings'),lib['single_rules'])
    return camera.normalize(s)

def sample_state(lib,name=None,root=ROOT):
    data=presets(root)
    raw=data['presets'][data['default'] if name is None else name]
    s=normalize_state(raw,lib)
    validate(s,lib)
    return s

def load_state(root=ROOT):
    lib=definitions(root)
    default=sample_state(lib,root=root)
    try:s={**default,**scene_framing.migrate(settings.read(Path(root)/'scene_explorer.json'),lib)}
    except FileNotFoundError:s=default
    return normalize_state(s,lib,default)

def save_state(s,root=ROOT):
    engine.save_json(Path(root)/'scene_explorer.json',s)

def profile_appearance(name,rng,root=ROOT):
    """Sample only appearance axes; exclude pose, solo, equipment and scene directives."""
    data=profiles.load(name,root)
    c,lib=data['config'],data['prompts']
    tags=[]
    genes={}
    for k in APPEARANCE:
        if k=='exposure' and c.get('clothing_mode')=='detailed':continue
        if k=='outfit' and c.get('clothing_mode')!='detailed':continue
        if k=='mechanical' and c.get('anatomy',{}).get('enabled'):continue
        sel=c.get(k)
        if not sel or k not in lib:continue
        if k in explorer.NUMBERS:
            vals=bands.domains(sel,lib[k],minimum=bands.mechanical_minimum(lib[k]) if k=='mechanical' else 0,named=True)
            val=rng.choice(vals);rule=bands.find(lib[k],val,bands.mechanical_minimum(lib[k]) if k=='mechanical' else 0)
        else:
            vals=[sel['value']] if sel['mode']=='fixed' else sel['candidates']
            val=rng.choice(vals);rule=lib[k][val]
        genes[k]=val
        explorer.edits(tags,rule,'positive')
    return ', '.join(tags),genes

def sample(s,lib,rng,root=ROOT,include_wider=False):
    g={k:rng.choice(s[k]) for k in AXES}
    modes=camera.mode_candidates(s)
    mode=modes[0] if len(modes)==1 else rng.choice(modes)
    distances=camera.distance_candidates(s,mode)
    # Fixed choices preserve the previous RNG sequence.
    distance=distances[0] if len(distances)==1 else rng.choice(distances)
    g.update(shot_mode=mode,camera_distance=distance)
    for role in (('a',) if g['shot_mode']=='first' else ('a','b')):
        if not include_wider and g['shot_mode']=='first' and g['camera_distance']=='顔アップ':
            g[role]='';g[role+'_profile']='';g[role+'_genes']={};continue
        name=s.get(role+'_profile','').strip()
        if name:
            appearance,genes=profile_appearance(name,rng,root)
        else:appearance,genes=s[role].strip(),{}
        extra=s.get(role+'_extra','').strip()
        g[role]=', '.join(x for x in (appearance,extra) if x)
        g[role+'_profile']=name;g[role+'_genes']=genes
    g['single_selected']=single.sample(s,lib['single_rules'],random.Random(rng.getstate()[1][0]+rng.getstate()[1][-1]))
    g['negative_extra']=s.get('negative_extra','')
    g['seed']=rng.randrange(2**32)
    return g

def prompt(g,lib,safety,framing=None):
    # Do not reuse the single-character base or its negative prompt.
    interaction=lib['interaction'][g['interaction']]
    if framing is None:framing=[lib['composition'][g['composition']],lib['camera_angle'].get(g.get('camera_angle','unspecified'),'')]
    tags=[*lib['base']['positive'],interaction,*[t for t in framing if t],
          lib['policy']['role_prefix']['a']+g['a'],lib['policy']['role_prefix']['b']+g['b'],lib['lighting'][g['lighting']]]
    neg=list(lib['base']['negative'])
    image_quality.apply(tags,neg,lib.get('image_quality'))
    neg.extend(t.strip() for t in g.get('negative_extra','').split(',') if t.strip())
    for axis in ('background','style'):
        rule=lib[axis][g[axis]]
        explorer.edits(tags,rule,'positive');explorer.edits(neg,rule,'negative')
    # Shared safety constraints are applied last, with no user removal rules.
    tags.extend(safety.get('positive_add',[]));neg.extend(safety.get('negative_add',[]))
    return ', '.join(dict.fromkeys(tags)),', '.join(dict.fromkeys(neg))

def validate(s,lib):
    key=s.get('model_profile','anime')
    if key not in lib['model_profiles']:raise ValueError('Unknown model profile')
    lib=model_profiles.library(lib,key,lib['model_profiles'])
    for k in AXES:
        vals=s.get(k)
        if not isinstance(vals,list) or not vals or any(v not in lib[k] for v in vals):raise ValueError(k+': select at least one candidate')
    modes=camera.mode_candidates(s)
    if not modes or any(not isinstance(m,str) or m not in camera.MODES for m in modes) or len(set(modes))!=len(modes):raise ValueError('視点を1つ以上選択してください')
    for mode in modes:
        distances=camera.distance_candidates(s,mode)
        if not distances or any(not isinstance(d,str) or d not in camera.DISTANCES[mode] for d in distances) or len(set(distances))!=len(distances):raise ValueError(camera.MODES[mode]+': 撮影距離を1つ以上選択してください')
    for role in (('a','b') if 'third' in modes else ('a',)):
        if camera.face_only(s):continue
        if not s.get(role+'_profile','').strip() and not s.get(role,'').strip():raise ValueError('Character '+role.upper()+' is empty')
    if type(s['count']) is not int or not 1<=s['count']<=10000:raise ValueError('枚数は1～10000')
    if any(type(s[k]) is not int or not 64<=s[k]<=4096 or s[k]%8 for k in ('width','height')):raise ValueError('解像度は64～4096、8の倍数')
    if (s['width'],s['height'])!=camera.SIZES[modes[0]] or s['quality']!='standard':raise ValueError('視点に対応した解像度が必要です')
    if s['seed']!='':int(s['seed'])

def camera_prompt(g,lib,safety,*,apply_hand_policy=True):
    g,p,n=camera.build(g,lib,safety,prompt,explorer.edits,image_quality.apply)
    if apply_hand_policy:
        p,n=hand_trial.normal(p,n,g,lib['policy'])
    return g,p,n

def preview(s,root=ROOT):
    lib=definitions(root);validate(s,lib)
    lib=model_profiles.library(lib,s.get('model_profile','anime'),lib['model_profiles'])
    rng=random.Random(int(s['seed']) if s['seed']!='' else secrets.randbits(64))
    g=sample(s,lib,rng,root)
    _,p,n=camera_prompt(g,lib,settings.prompt_definition(root,'safety'))
    return p,n

def plan(s,root=ROOT):
    root=Path(root);lib=definitions(root);s=copy.deepcopy(s)
    for key in ('face_enabled','face_denoise','face_model'):s.pop(key,None)
    validate(s,lib)
    config=settings.resolve(root);base=engine.load_json(workflow_path(root,config['workflow']));engine.assert_nodes(base)
    base['11']['inputs'].update(width=s['width'],height=s['height'],batch_size=1)
    config['quality']='standard';config['cfg']=[5.0];config['steps']=[32]
    key,rule=model_profiles.profile(s,root)
    lib=model_profiles.library(lib,key,lib['model_profiles'])
    model_profiles.configure(base,config,key,rule)
    search=int(s['seed']) if s['seed']!='' else secrets.randbits(64);rng=random.Random(search)
    safety=settings.prompt_definition(root,'safety')
    folder=image_store.directory(root);run=image_store.run_id();names=image_store.names(folder,run,s['count'])
    manifest=dict(config=config,scene_settings=copy.deepcopy(s),prompts={'scene_explorer':lib,'safety':safety},slots=names,search_seed=search,requested_count=s['count'],planning_complete=False)
    plans=[]
    for name in names:
        g=sample(s,lib,rng,root);g,pos,neg=camera_prompt(g,lib,safety)
        g['model_profile']=key
        w=copy.deepcopy(base);g['cfg']=rng.choice(config['cfg']);g['steps']=rng.choice(config['steps'])
        width,height=camera.SIZES[g['shot_mode']]
        w['11']['inputs'].update(width=width,height=height)
        w['3']['inputs']['text']=pos;w['4']['inputs']['text']=neg
        w['14']['inputs'].update(seed=g['seed'],cfg=g['cfg'],steps=g['steps'])
        w,qi=quality.finalize(config,w);engine.configure_output(w,config,'SceneExplorer/'+run+'/'+name)
        m=dict(image=name+'.png',status='planned',asset_type='scene',art_style='normal',quality=s['quality'],genes=g,seed=g['seed'],cfg=g['cfg'],steps=g['steps'],rating=None,variant_label='SceneExplorer | '+g['interaction']+' | '+g['camera_distance']+' | '+camera.MODES[g['shot_mode']],positive_prompt=pos,negative_prompt=neg,api_workflow=w,checkpoint=w['17']['inputs']['ckpt_name'],width=qi['width'],height=qi['height'],quality_details=qi,search_seed=search,signature=explorer.signature(w),run_id=run,temp_cleanup=engine.temp_cleanup.policy(config))
        plans.append(m)
    path=folder/'runs'/(run+'.json');engine.save_json(path,manifest)
    for m in plans:engine.save_json(folder/(Path(m['image']).stem+'.json'),m)
    manifest['planning_complete']=True;engine.save_json(path,manifest)
    return folder,plans,config

def generate(s,stop=None,on_progress=None,on_gpu=None,on_image_saved=None,root=ROOT,dry=False):
    from power import prevent_sleep
    folder=image_store.directory(root)
    with engine.run_lock(folder):
        folder,plans,c=plan(s,root)
        if not dry:
            model_profiles.available(c['server'],plans[0]['checkpoint'])
            with prevent_sleep(c.get('prevent_idle_sleep',True)):
                engine._execute_plans(c['server'],folder,plans,c['timeout_seconds'],stop,on_progress,c.get('gpu_cooling'),on_gpu,on_image_saved)
        return plans

def main():
    p=argparse.ArgumentParser();p.add_argument('--dry-run',action='store_true');p.add_argument('--generate',action='store_true');a=p.parse_args()
    if a.dry_run or a.generate:generate(load_state(),dry=a.dry_run)
    else:
        from scene_explorer_gui import gui
        gui()
if __name__=='__main__':main()
