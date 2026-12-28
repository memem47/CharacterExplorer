"""Single-character introduction art: independent appearance, style and pose."""
import copy,random,secrets
from pathlib import Path
import engine,settings,explorer,quality,image_store,image_quality
from paths import ROOT,workflow_path
import model_profiles

def definitions(root=ROOT,model_profile='anime'):
    d=settings.prompt_definition(root,'character_intro')
    d['styles']=settings.prompt_definition(root,'render_style')
    d['base']=settings.prompt_definition(root,'base')
    d['image_quality']=image_quality.validate(settings.prompt_definition(root,'image_quality'))
    d['policy']=settings.prompt_definition(root,'character_intro_policy')
    data=model_profiles.load(root)
    d['styles']=model_profiles.styles(d['styles'],model_profile,data)
    if model_profile!='anime':
        rule=data[model_profile]
        d['default_style']=next(iter(d['styles']))
        for name in ('base','image_quality'):
            for axis in ('positive','negative'):
                d[name][axis]=[t for t in d[name][axis] if t.casefold() not in {x.casefold() for x in rule.get(axis+'_remove',[])}]
    return d

def unique(tags):
    return ', '.join(dict.fromkeys(t.strip() for t in tags if t.strip()))

def split(text):return [t.strip() for t in text.replace('\n',',').split(',') if t.strip()]

def validate(s,d):
    if not s['character'].strip():raise ValueError('キャラクタープロンプトを入力してください')
    for field,choices in (('styles',d['styles']),('poses',d['poses'])):
        values=s[field]
        if not values or any(v not in choices for v in values) or len(set(values))!=len(values):raise ValueError(field+': 候補を選択してください')
    if s['background'] not in d['backgrounds']:raise ValueError('背景が不正です')
    if type(s['count'])!=int or not 1<=s['count']<=1000:raise ValueError('生成枚数は1～1000')
    if s['seed']!='':int(s['seed'])

def prompt(s,d,style,pose,safety,portrait=False):
    policy=d['policy']
    base_remove=set(policy['base_positive_remove'])
    presentation_remove=set(policy['presentation_positive_remove'])
    common=[t for t in d['base']['positive'] if t.casefold() not in base_remove]
    common.extend(t for t in d['positive'] if t.casefold() not in presentation_remove)
    n=list(d['base']['negative'])+list(d['negative'])
    image_quality.apply(common,n,d['image_quality'])
    explorer.edits(common,d['styles'][style],'positive')
    explorer.edits(n,d['styles'][style],'negative')
    common.extend(policy['positive_add'])
    n.extend(policy['negative_add'])
    if portrait:
        n=[t for t in n if t.casefold() not in policy['portrait_negative_remove']]
    p=common+split(s['character'])+d['poses'][pose]['positive']+d['backgrounds'][s['background']]['positive']
    if s['background']=='white' and 'white_control' in d:
        p.extend(d['white_control']['positive_add']);n.extend(d['white_control']['negative_add'])
    n.extend(split(s.get('negative','')))
    return unique(p+safety.get('positive_add',[])),unique(n+safety.get('negative_add',[]))

def plan(s,root=ROOT):
    root=Path(root);key,rule=model_profiles.profile(s,root);d=definitions(root,key)
    composed=s.get('composition')
    if composed is None:validate(s,d)
    elif type(s['count'])!=int or not 1<=s['count']<=1000:raise ValueError('生成枚数は1～1000')
    c=settings.resolve(root);c.update(quality='standard',cfg=[5.0],steps=[32])
    base=engine.load_json(workflow_path(root,c['workflow']));engine.assert_nodes(base)
    model_profiles.configure(base,c,key,rule)
    cfg=c['cfg'][0];steps=c['steps'][0]
    safety=settings.prompt_definition(root,'safety')
    search=int(s['seed']) if s['seed']!='' else secrets.randbits(64);rng=random.Random(search)
    folder=image_store.directory(root);run=image_store.run_id();names=image_store.names(folder,run,s['count'])
    plans=[]
    batches=s.get('training_batches')
    if batches is not None and len(batches)!=len(names):raise ValueError('教師画像計画枚数の不一致')
    for index,name in enumerate(names):
        item=batches[index] if batches is not None else s
        composed=item.get('composition')
        seed=rng.randrange(2**32) if composed is not None else None
        if composed is None:
            style=rng.choice(s['styles']);pose=rng.choice(s['poses']);seed=rng.randrange(2**32)
            pos,neg=prompt(s,d,style,pose,safety);width,height=1024,1536
        else:
            style=item['names']['style'];pose=item['names']['pose'];pos,neg=composed['positive'],composed['negative']
            import scene_camera
            width,height=scene_camera.SIZES[composed['mode']]
        w=copy.deepcopy(base);w['11']['inputs'].update(width=width,height=height,batch_size=1)
        w['3']['inputs']['text']=pos;w['4']['inputs']['text']=neg
        w['14']['inputs'].update(seed=seed,cfg=cfg,steps=steps)
        w,qi=quality.finalize(c,w);engine.configure_output(w,c,'CharacterIntro/'+run+'/'+name)
        if composed is None:
            g=dict(model_profile=key,shot_mode='first',camera_distance='全身',a=s['character'],style=style,intro_pose=pose,intro_background=s['background'],character_name=s.get('name',''),seed=seed)
            label='キャラ紹介 | '+style+' | '+d['poses'][pose]['label']
        else:
            g=dict(model_profile=key,shot_mode=composed['mode'],camera_distance=composed['distance'],a=item['components']['character']['positive'],style=style,intro_pose=pose,character_name=item['names']['character'],seed=seed,prompt_components=copy.deepcopy(item['components']),prompt_composition=copy.deepcopy(composed))
            label='プロンプト合成 | '+style+' | '+pose
            if batches is not None:
                g.update(training_case=item['training_case'],training_caption=item['training_caption'])
                label='LoRA教師候補 | '+pose
        plans.append(dict(image=name+'.png',status='planned',asset_type='scene',art_style='normal',quality='standard',genes=g,seed=seed,cfg=cfg,steps=steps,rating=None,variant_label=label,positive_prompt=pos,negative_prompt=neg,api_workflow=w,checkpoint=w['17']['inputs']['ckpt_name'],width=qi['width'],height=qi['height'],quality_details=qi,search_seed=search,signature=explorer.signature(w),run_id=run,temp_cleanup=engine.temp_cleanup.policy(c)))
    manifest=dict(config=c,scene_settings={'intro':copy.deepcopy(s)},prompts={'character_intro':d,'safety':safety},slots=names,search_seed=search,requested_count=len(plans),planning_complete=False)
    path=folder/'runs'/(run+'.json');engine.save_json(path,manifest)
    for m in plans:engine.save_json(folder/(Path(m['image']).stem+'.json'),m)
    manifest['planning_complete']=True;engine.save_json(path,manifest)
    return folder,plans,c

def generate(s,stop=None,on_progress=None,on_gpu=None,on_image_saved=None,root=ROOT):
    from power import prevent_sleep
    with engine.run_lock(image_store.directory(root)):
        folder,plans,c=plan(s,root)
        model_profiles.available(c['server'],plans[0]['checkpoint'])
        with prevent_sleep(c.get('prevent_idle_sleep',True)):
            engine._execute_plans(c['server'],folder,plans,c['timeout_seconds'],stop,on_progress,c.get('gpu_cooling'),on_gpu,on_image_saved)
    return plans
