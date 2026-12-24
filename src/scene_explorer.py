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
from paths import ROOT,workflow_path

AXES=('interaction','composition','background','lighting','style')
APPEARANCE=('gender','age','hairstyle','haircolor','skincolor','eyecolor','outfit','exposure','color','material','mechanical')
DEFAULTS=dict(a='adult woman, short silver-white bob, black eye visor, elegant opaque black gothic combat dress, tall black boots, human face',b='slender adult man, short silver-white hair, pale human face, white open-collar shirt, dark trousers',a_profile='',b_profile='',a_extra='long elegant sword',b_extra='slender sword',count=8,seed='',width=1216,height=832,quality='standard',interaction=['対峙','剣戟'],composition=['左右・全身'],background=['廃墟・緑に覆われた都市'],lighting=['幻想・逆光'],style=['幻想・透明感'],negative_extra='bulky mecha, robot armor, exposed machinery, mechanical face, red armored robot')
STYLE_ALIASES={'アニメ':'アニメ・セル画','半写実':'半写実・コンセプトアート','写実':'リアル・写実イラスト','漫画':'漫画・力強いペンタッチ','絵画':'幻想・精密絵画'}
SHARED={'background':'background','style':'render_style'}
FALLBACK_BACKGROUND='廃墟・緑に覆われた都市'
NEG='worst quality, low quality, lowres, merged bodies, duplicate character, third character, crowd, extra limbs, extra fingers, text, watermark'

def definitions(root=ROOT):
    lib=copy.deepcopy(settings.prompt_definition(root,'scene_explorer'))
    for axis,key in SHARED.items():
        shared=settings.prompt_definition(root,key)
        # Keep old scene-specific custom choices, but common definitions win on overlap.
        legacy=lib.get(axis,{})
        lib[axis]={**{k:{'positive_add':[v]} for k,v in legacy.items() if isinstance(v,str) and k not in STYLE_ALIASES},**shared}
        if axis=='background':
            # A local override may intentionally omit new standard backgrounds.
            # Offer the generic sample as a fallback without writing to local files.
            standard=settings.read(settings.REPO/'defaults/prompts/background.json')
            lib[axis].setdefault(FALLBACK_BACKGROUND,standard[FALLBACK_BACKGROUND])
    for axis in AXES:
        choices=lib.get(axis)
        if not isinstance(choices,dict) or not choices:raise ValueError('Invalid scene definition: '+axis)
        for v in choices.values():
            if axis in SHARED:
                if not isinstance(v,dict) or any(not isinstance(v.get(k,[]),list) or any(not isinstance(t,str) for t in v.get(k,[])) for k in ('positive_add','positive_remove','negative_add','negative_remove')):
                    raise ValueError('Invalid shared rule: '+axis)
            elif not isinstance(v,str) or not v.strip():raise ValueError('Invalid scene definition: '+axis)
    return lib

def normalize_state(s,lib):
    s=copy.deepcopy(s)
    for axis in AXES:
        vals=s.get(axis,[])
        if axis=='style':vals=[v if v in lib[axis] else STYLE_ALIASES.get(v,v) for v in vals]
        valid=list(dict.fromkeys(v for v in vals if v in lib[axis]))
        s[axis]=valid or [v for v in DEFAULTS[axis] if v in lib[axis]] or [next(iter(lib[axis]))]
    return s

def sample_state(lib):
    return normalize_state(DEFAULTS,lib)

def load_state(root=ROOT):
    try:s={**DEFAULTS,**settings.read(Path(root)/'scene_explorer.json')}
    except FileNotFoundError:s=copy.deepcopy(DEFAULTS)
    return normalize_state(s,definitions(root))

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

def sample(s,lib,rng,root=ROOT):
    g={k:rng.choice(s[k]) for k in AXES}
    for role in ('a','b'):
        name=s.get(role+'_profile','').strip()
        if name:
            appearance,genes=profile_appearance(name,rng,root)
        else:appearance,genes=s[role].strip(),{}
        extra=s.get(role+'_extra','').strip()
        g[role]=', '.join(x for x in (appearance,extra) if x)
        g[role+'_profile']=name;g[role+'_genes']=genes
    g['negative_extra']=s.get('negative_extra','')
    g['seed']=rng.randrange(2**32)
    return g

def prompt(g,lib,safety):
    # Do not reuse the single-character base or its negative prompt.
    tags=['two distinct adult characters',lib['interaction'][g['interaction']],lib['composition'][g['composition']],
          'character A: '+g['a'],'character B: '+g['b'],lib['lighting'][g['lighting']]]
    neg=NEG.split(', ')
    neg.extend(t.strip() for t in g.get('negative_extra','').split(',') if t.strip())
    for axis in ('background','style'):
        rule=lib[axis][g[axis]]
        explorer.edits(tags,rule,'positive');explorer.edits(neg,rule,'negative')
    # Shared safety constraints are applied last, with no user removal rules.
    tags.extend(safety.get('positive_add',[]));neg.extend(safety.get('negative_add',[]))
    return ', '.join(dict.fromkeys(tags)),', '.join(dict.fromkeys(neg))

def validate(s,lib):
    for k in AXES:
        vals=s.get(k)
        if not isinstance(vals,list) or not vals or any(v not in lib[k] for v in vals):raise ValueError(k+': select at least one candidate')
    for role in ('a','b'):
        if not s.get(role+'_profile','').strip() and not s.get(role,'').strip():raise ValueError('Character '+role.upper()+' is empty')
    if type(s['count']) is not int or not 1<=s['count']<=10000:raise ValueError('枚数は1～10000')
    if any(type(s[k]) is not int or not 64<=s[k]<=4096 or s[k]%8 for k in ('width','height')):raise ValueError('解像度は64～4096、8の倍数')
    if s['quality'] not in ('low','standard','high','ultra'):raise ValueError('Invalid scene quality')
    if s['seed']!='':int(s['seed'])

def preview(s,root=ROOT):
    lib=definitions(root);validate(s,lib)
    rng=random.Random(int(s['seed']) if s['seed']!='' else secrets.randbits(64))
    g=sample(s,lib,rng,root)
    return prompt(g,lib,settings.prompt_definition(root,'safety'))

def plan(s,root=ROOT):
    root=Path(root);lib=definitions(root);validate(s,lib)
    config=settings.resolve(root);base=engine.load_json(workflow_path(root,config['workflow']));engine.assert_nodes(base)
    base['11']['inputs'].update(width=s['width'],height=s['height'],batch_size=1)
    config,base=quality.effective(config,base,s['quality'])
    search=int(s['seed']) if s['seed']!='' else secrets.randbits(64);rng=random.Random(search)
    safety=settings.prompt_definition(root,'safety')
    folder=image_store.directory(root);run=image_store.run_id();names=image_store.names(folder,run,s['count'])
    manifest=dict(config=config,scene_settings=copy.deepcopy(s),prompts={'scene_explorer':lib,'safety':safety},slots=names,search_seed=search,requested_count=s['count'],planning_complete=False)
    plans=[]
    for name in names:
        g=sample(s,lib,rng,root);pos,neg=prompt(g,lib,safety)
        w=copy.deepcopy(base);g['cfg']=rng.choice(config['cfg']);g['steps']=rng.choice(config['steps'])
        w['3']['inputs']['text']=pos;w['4']['inputs']['text']=neg
        w['14']['inputs'].update(seed=g['seed'],cfg=g['cfg'],steps=g['steps'])
        w,qi=quality.finalize(config,w);engine.configure_output(w,config,'SceneExplorer/'+run+'/'+name)
        m=dict(image=name+'.png',status='planned',asset_type='scene',art_style='normal',quality=s['quality'],genes=g,seed=g['seed'],cfg=g['cfg'],steps=g['steps'],rating=None,variant_label='SceneExplorer | '+g['interaction']+' | '+g['composition'],positive_prompt=pos,negative_prompt=neg,api_workflow=w,checkpoint=w['17']['inputs']['ckpt_name'],width=qi['width'],height=qi['height'],quality_details=qi,search_seed=search,signature=explorer.signature(w),run_id=run,temp_cleanup=engine.temp_cleanup.policy(config))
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
