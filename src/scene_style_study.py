"""Paired default-only style study, using the normal scene prompt pipeline."""
import copy,random,secrets
from pathlib import Path
import engine,settings,explorer,quality,image_store
import scene_explorer as se
import scene_camera as camera
import scene_single as single
import character_library as library
import character_intro as intro
import scene_openpose as op
from paths import ROOT,REPO,workflow_path

def definitions():
    return se.definitions(REPO/'defaults'),settings.read(REPO/'defaults/prompts/scene_style_study.json')

def cases(lib,spec):
    base=se.sample_state(lib,spec['preset'],REPO/'defaults')
    for case in spec['cases']:
        s=copy.deepcopy(base)
        s.update(shot_mode=case['shot_mode'],camera_distance=case['camera_distance'],
                 interaction=[case['interaction']],composition=[case['composition']],
                 background=[spec['background']],lighting=[spec['lighting']],
                 camera_angle=[spec['camera_angle']],style=[next(iter(lib['style']))])
        if case.get('omit_weapons'):s.update(a_extra='',b_extra='')
        if case['shot_mode']=='first':
            for key,value in spec['portrait'].items():
                if value not in single.choices(lib['single_rules'],key):raise ValueError('Invalid default portrait choice: '+key+' / '+value)
                s['single_settings'][key]={'enabled':True,'values':[value]}
        camera.normalize(s);se.validate(s,lib)
        yield case,s

def variants(lib,experiment,spec):
    """Return condition ID, display name, actual style key and control changes."""
    if experiment in (11,12,13,14,15,16,19,20):
        return [(v['id'],v['label'],v['source'],[]) for v in spec['styles']]
    if experiment==7:
        return [(f'S{i:02d}',name,name,[]) for i,name in enumerate(lib['style'],1)]
    extension=settings.read(REPO/'defaults/prompts/scene_style_round2.json')
    if experiment==9:
        return [(v['id'],v['label'],'アニメ・セル画',v['changes']) for v in extension['control']['variants']]
    if experiment==10:extension=settings.read(REPO/'defaults/prompts/scene_style_round3.json')
    elif experiment!=8:raise ValueError('Unknown style experiment')
    result=[]
    for v in extension['styles']:
        name=v['label']
        if 'source' in v:style=v['source']
        else:
            style=name
            rule=copy.deepcopy(lib['style']['アニメ・柔らかな彩色'])
            rule['positive_add']=v['positive_add']
            lib['style'][style]=rule
        result.append((v['id'],name,style,[]))
    return result

def controlled_prompt(g,lib,safety,changes):
    """Experiment-only variants; standard safety and normal camera pipeline retained."""
    if not changes:return se.camera_prompt(g,lib,safety)
    spec=settings.read(REPO/'defaults/prompts/scene_style_round2.json')['control']
    g=copy.deepcopy(g);lib=copy.deepcopy(lib)
    if 'short' in changes:
        for role in ('a','b'):
            g[role]=spec['roles'][role]
            if g['interaction']=='剣戟':
                g[role]+=', '+spec['duel_suffix'][role]
    if 'position' in changes:
        lib['policy']['role_prefix']=copy.deepcopy(spec['position'])
        g['composition']='left_right'
    if 'count' in changes:lib['base']['positive']=spec['prefix']+lib['base']['positive']
    if 'negative' in changes:lib['base']['negative']+=spec['negative']
    return se.camera_prompt(g,lib,safety)

def apply_style_variants(styles,variants):
    """Apply experiment-only changes to independent copies of the source rules."""
    for v in variants:
        if not any(k in v for k in ('positive_add','positive_append','positive_omit')):continue
        rule=copy.deepcopy(styles[v['source']])
        additions=list(v.get('positive_add',rule.get('positive_add',[])))+v.get('positive_append',[])
        omit=set(v.get('positive_omit',[]))
        if not omit.issubset(additions):raise ValueError('Unknown style omission: '+v['id'])
        rule['positive_add']=[t for t in additions if t not in omit]
        if omit:rule['positive_remove']=list(dict.fromkeys(rule.get('positive_remove',[])+sorted(omit)))
        styles[v['label']]=rule
        v['source']=v['label']

def plan(n=2,seed='',root=ROOT,experiment=7,control_id='C01',character_name='',character_names=None):
    if experiment not in (*range(7,17),19,20):raise ValueError('Unknown or retired style experiment')
    if type(n)!=int or not 1<=n<=10:raise ValueError('Seed組数は1～10')
    root=Path(root);lib,spec=definitions();config=settings.resolve(root)
    base=engine.load_json(workflow_path(root,config['workflow']));engine.assert_nodes(base)
    config.update(quality='standard',cfg=[5.0],steps=[32])
    safety=settings.prompt_definition(root,'safety')
    search=int(seed) if seed!='' else secrets.randbits(64);rng=random.Random(search)
    if experiment==10:
        solo=settings.read(REPO/'defaults/prompts/scene_style_round3.json')
        spec.update(cases=solo['cases'],portrait=solo['portrait'])
        lib['camera']['first_interaction']=solo['framing']
        lib['camera']['shots']['first'].update(solo['shots'])
        lib['single_base']['negative']+=solo['negative_add']
        # Permit standing in this isolated experiment only.
        lib['policy']['solo_exclude']=[t for t in lib['policy']['solo_exclude'] if t!='standing']
    if experiment in (11,12,13,14,15,16,19,20):
        spec=op.study_spec() if experiment==19 else settings.read(REPO/'defaults/prompts'/({11:'scene_style_round4.json',12:'scene_style_round5.json',13:'scene_style_round6.json',14:'scene_style_round7.json',15:'scene_pose_round1.json',16:'scene_mouth_round1.json',20:'scene_pixel_round1.json'}[experiment]))
        chosen=list(character_names or []) if experiment in (12,13,14,15,16,19,20) else [character_name]
        if not chosen or len(set(chosen))!=len(chosen):raise ValueError('登録キャラを重複なく選択してください')
        characters=[library.load(name,root) for name in chosen]
        subjects=[(dict(case,character_index=i),character) for i,character in enumerate(characters,1) for case in spec['cases']]
        intro_def=intro.definitions(REPO/'defaults')
        if experiment in (12,13,14,15,16,19,20):
            intro_def['styles'].update(settings.read(REPO/'defaults/prompts/preferred_style.json'))
            apply_style_variants(intro_def['styles'],spec['styles'])
            intro_def['white_control']=spec['white_control']
    else:
        subjects=list(cases(lib,spec))
    if experiment==10:
        for case,state in subjects:
            state.update(a=solo['appearance'],a_extra='',a_profile='',b_profile='',b_extra='')
            state['single_settings']={k:{'enabled':k in single.DEFAULT_ON,'values':[]} for k in single.ORDER}
            for k,v in solo['portrait'].items():state['single_settings'][k]={'enabled':True,'values':[v]}
    pose_def=op.definition() if experiment==19 else None
    pose_images=op.prepare(config['server'],pose_def,*camera.SIZES['first']) if pose_def else {}
    pose_conditions={v['id']:v for v in pose_def['conditions']} if pose_def else {}
    conditions=variants(lib,experiment,spec)
    control_variants={v[0]:v[3] for v in variants(lib,9,spec)}
    if control_id not in control_variants:raise ValueError('Unknown control condition')
    if experiment==9:subjects=[(case,state) for case,state in subjects if case['shot_mode']=='third']
    styles=[v[1] for v in conditions]
    folder=image_store.directory(root);run=image_store.run_id()
    names=image_store.names(folder,run,n*len(subjects)*len(styles))
    plans=[];rows=[];labels={};table={}
    for group in range(1,n+1):
        shared_seed=rng.randrange(2**32)
        for case,state in subjects:
            common=se.sample(state,lib,random.Random(shared_seed)) if experiment not in (11,12,13,14,15,16,19,20) else {}
            for condition,label,style,changes in conditions:
                code=case['id'] if experiment in (15,20) else condition+'-'+case['id']
                labels[code]=label+' / '+case['label']
                g=copy.deepcopy(common);g.update(style=style,seed=shared_seed,cfg=config['cfg'][0],steps=config['steps'][0])
                selected=changes if experiment==9 else control_variants[control_id] if experiment==8 and case['shot_mode']=='third' else []
                if experiment in (11,12,13,14,15,16,19,20):
                    character=state;appearance=character['prompt']
                    effective=character.get('portrait_prompt',appearance) if case['id']=='portrait' else appearance
                    extra=character.get('negative','')
                    if case['id']=='portrait':extra+=', '+character.get('portrait_negative','')
                    if experiment==16:
                        if condition!='A01':
                            change=spec['mouth'];effective=intro.unique([t for t in intro.split(effective) if t.casefold() not in change['remove']]+change['add'])
                        if condition=='A03':extra+=', '+intro.unique(spec['mouth']['negative'])
                    g.update(shot_mode='first',camera_distance=case['camera_distance'],a=effective,character_name=character['name'])
                    if experiment in (12,13,14,15,16,19,20):g['study_character_index']=case['character_index']
                    if experiment in (15,19,20):g['intro_pose']=case['id']
                    d=copy.deepcopy(intro_def)
                    d['positive']=spec['positive']+case['framing']
                    if case['id']=='portrait':d['negative']=[t for t in d['negative'] if t not in ('cropped','out of frame')]
                    d['negative']+=case.get('negative',[])
                    d['poses']={'fixed':{'positive':case['pose']}}
                    pos,neg=intro.prompt({'character':effective,'background':'white','negative':extra},d,style,'fixed',safety,portrait=case['id']=='portrait')
                else:
                    g,pos,neg=controlled_prompt(g,lib,safety,selected)
                cfg=config['cfg'][0];steps=config['steps'][0]
                g.update(model_profile='anime',cfg=cfg,steps=steps)
                width,height=camera.SIZES[g['shot_mode']]
                w=copy.deepcopy(base);w['11']['inputs'].update(width=width,height=height,batch_size=1)
                w['3']['inputs']['text']=pos;w['4']['inputs']['text']=neg
                w['14']['inputs'].update(seed=shared_seed,cfg=cfg,steps=steps)
                if experiment==19:
                    control=pose_conditions[condition]
                    g.update(openpose_strength=control['strength'],openpose_image=pose_images[case['id']],openpose_model=pose_def['model'],openpose_start=pose_def['start'],openpose_end=pose_def['end'])
                    w=op.apply(w,control,pose_def,pose_images[case['id']])
                w,qi=quality.finalize(config,w);name=names[len(plans)]
                engine.configure_output(w,config,'SceneStyleStudy/'+run+'/'+name)
                m=dict(image=name+'.png',status='planned',asset_type='scene',art_style='normal',
                       quality='comparison',genes=g,seed=shared_seed,cfg=cfg,steps=steps,rating=None,
                       variant_label='画風厳選 | '+labels[code],comparison_group=group,comparison_condition=code,
                       study_style=label,study_subject=case['id'],study_control=condition if experiment in (9,19) else control_id if experiment==8 and case['shot_mode']=='third' else 'C01',positive_prompt=pos,negative_prompt=neg,
                       api_workflow=w,checkpoint=w['17']['inputs']['ckpt_name'],width=width,height=height,
                       quality_details=qi,search_seed=search,signature=explorer.signature(w),run_id=run,
                       temp_cleanup=engine.temp_cleanup.policy(config))
                if experiment in (10,11,12,13,14,15,16,19,20):m['study_structure_review']=None;m['study_experiment']=experiment
                table[code]=[width,height,steps,case['id'],False]
                plans.append(m)
                rows.append({k:copy.deepcopy(m[k]) for k in ('image','comparison_group','comparison_condition','study_style','study_subject','study_control','seed','cfg','steps','width','height','checkpoint','genes','positive_prompt','negative_prompt')})
    manifest=dict(config=config,scene_settings={'study':'default_styles','character_name':character_name if experiment==11 else '', 'character_names':chosen if experiment in (11,12,13,14,15,16,19,20) else []},prompts={'scene_explorer':lib,'safety':safety,**({'character_intro':intro_def} if experiment in (11,12,13,14,15,16,19,20) else {})},
                  slots=names,requested_count=len(plans),search_seed=search,planning_complete=False,
                  comparison={'experiment':experiment,'seed_count':n,'conditions':table,'labels':labels,'styles':styles,'subjects':spec['cases'] if experiment in (12,13,14,15,16,19,20) else [case for case,state in subjects],'control_id':control_id,'rows':rows})
    p=folder/'runs'/(run+'.json');engine.save_json(p,manifest)
    for m in plans:engine.save_json(folder/(Path(m['image']).stem+'.json'),m)
    manifest['planning_complete']=True;engine.save_json(p,manifest)
    return folder,plans,config,run

def generate(n,seed='',stop=None,on_progress=None,on_gpu=None,on_image_saved=None,root=ROOT,experiment=7,control_id='C01',character_name='',character_names=None):
    from power import prevent_sleep
    import scene_comparison
    with engine.run_lock(image_store.directory(root)):
        folder,plans,c,run=plan(n,seed,root,experiment,control_id,character_name,character_names)
        try:
            with prevent_sleep(c.get('prevent_idle_sleep',True)):
                engine._execute_plans(c['server'],folder,plans,c['timeout_seconds'],stop,on_progress,c.get('gpu_cooling'),on_gpu,on_image_saved)
        finally:output=scene_comparison.report(run,root)
    if experiment==20:
        import pixel_study
        pixel_study.export(run,root)
    return output,run
