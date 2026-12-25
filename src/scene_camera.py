"""Camera-specific prompt policies shared by preview, normal generation and trial 4."""
import copy
import scene_prompt_trial as trial
import scene_single as single
import scene_policy

MODES={'third':'三人称（2人）','first':'一人称（1人）'}
DISTANCES={'third':('胸上','腰上','膝上','全身','広め全身'),'first':('顔アップ','胸上','腰上','全身')}
SIZES={'third':(1536,1024),'first':(1024,1536)}
CODES={'third':'STUVW','first':('X','Y','Z','AA')}

def validate_definition(rule,policy=None):
    policy=scene_policy.load() if policy is None else policy
    # Older local overrides remain valid; fill only the newly introduced shot.
    rule=copy.deepcopy(rule)
    first=rule.get('shots',{}).get('first')
    if isinstance(first,dict):
        for label in DISTANCES['first']:
            key=scene_policy.label_id(label)
            if key in policy['legacy_camera_defaults']['first']:
                first.setdefault(label,policy['legacy_camera_defaults']['first'][key])
    for mode,distances in DISTANCES.items():
        if not isinstance(rule.get('shots',{}).get(mode),dict) or any(not isinstance(rule['shots'][mode].get(d),str) or not rule['shots'][mode][d].strip() for d in distances):
            raise ValueError('scene_camera.json: missing camera definition '+mode)
    if not isinstance(rule.get('first_interaction'),str) or not rule['first_interaction'].strip():raise ValueError('scene_camera.json: missing first_interaction')
    return rule

def mode_candidates(s):
    raw=s.get('shot_mode','third')
    return raw if isinstance(raw,list) else [raw]

def distance_candidates(s,mode=None):
    raw=s.get('camera_distance','腰上')
    if isinstance(raw,dict):
        if mode is None:mode=mode_candidates(s)[0]
        raw=raw.get(mode,[])
    return raw if isinstance(raw,list) else [raw]

def face_only(s):
    return mode_candidates(s)==['first'] and distance_candidates(s,'first')==['顔アップ']

def normalize(s):
    modes=list(dict.fromkeys(m for m in mode_candidates(s) if isinstance(m,str) and m in MODES)) or ['third']
    pools={}
    for mode in modes:
        valid=list(dict.fromkeys(v for v in distance_candidates(s,mode) if isinstance(v,str) and v in DISTANCES[mode]))
        if not valid:
            valid=['全身' if mode=='third' and any('全身' in x for x in s.get('composition',[])) else '腰上' if mode=='third' else '胸上']
        pools[mode]=valid
    mode=modes[0]
    distance=pools[mode][0] if len(pools[mode])==1 else pools[mode]
    s.update(shot_mode=mode if len(modes)==1 else modes,
             camera_distance=distance if len(modes)==1 else pools,
             width=SIZES[mode][0],height=SIZES[mode][1],quality='standard')
    return s

def unique(tags):
    return ', '.join(dict.fromkeys(tags))

def build(g,lib,safety,prompt,edits,apply_quality):
    g=copy.deepcopy(g);mode=g.get('shot_mode','third');distance=g.get('camera_distance','腰上')
    policy=lib['policy'];solo_exclude=set(policy['solo_exclude']);crop_neg=set(policy['crop_negative'])
    protected_p={t.casefold() for t in safety.get('positive_add',[])}
    protected_n={t.casefold() for t in safety.get('negative_add',[])}
    camera=lib['camera']['shots'][mode][distance]
    close=distance in ('顔アップ','胸上','腰上')
    roles=('a',) if mode=='first' else ('a','b')
    for role in roles:
        if close:g[role]=trial.compact(g[role],policy)
        # Preserve user gender wording; age and safety rules remain independent.
        g[role]=unique(trial.split(g[role]))
    if mode=='third':
        adjusted=copy.deepcopy(lib)
        # Distance, angle and placement are independent inputs, never overwrite definitions.
        composition=lib['composition'][g['composition']]
        angle=lib['camera_angle'].get(g.get('camera_angle','unspecified'),'')
        framing=[camera,angle,composition]
        interaction_id=scene_policy.label_id(g['interaction'])
        if distance in ('全身','広め全身') and interaction_id in policy['full_interaction']:
            adjusted['interaction'][g['interaction']]=policy['full_interaction'][interaction_id]
        g.pop('single_selected',None)
        pos,neg=prompt(g,adjusted,safety,framing=framing)
        p=trial.split(pos);n=trial.split(neg)
        conflicts=set(policy['third_negative_remove'])
        if close or distance=='膝上':conflicts|=crop_neg
        else:
            n.extend(policy['crop_negative'])
        n=[t for t in n if t.casefold() not in conflicts or t.casefold() in protected_n]
    else:
        base=lib['single_base']
        p=[t for t in base['positive'] if t.casefold() not in solo_exclude]
        n=list(base['negative'])
        selected=g.get('single_selected',dict.fromkeys(single.DEFAULT_ON,True))
        quality_tags=set(policy['quality_tags'])
        p=[t for t in p if t.casefold() not in quality_tags]
        portrait=distance in ('顔アップ','胸上')
        if portrait:
            # Structured portrait settings are the only default source of appearance.
            p=[]
            if distance=='胸上' and 'portrait_free_text' in selected:p.extend(trial.split(g['a']))
            if distance=='顔アップ':
                g['a']='';g['a_profile']='';g['a_genes']={}
                g['single_selected']={k:v for k,v in selected.items() if single.visible(k,distance)}
                selected=g['single_selected']
            n=[t for t in n if t.casefold() not in set(policy['portrait_negative_remove'])]
        else:p=trial.split(g['a'])+p
        g['single_prompt_trace']=single.apply(p,n,selected,lib['single_rules'],distance,policy)
        if 'lighting' in selected:p.extend(trial.split(lib['lighting'][g['lighting']]))
        n.extend(trial.split(g.get('negative_extra','')))
        for axis in ('background','style'):
            if axis in selected:
                edits(p,lib[axis][g[axis]],'positive');edits(n,lib[axis][g[axis]],'negative')
        if 'image_quality' in selected:
            p.extend(t for t in base['positive'] if t.casefold() in quality_tags)
            apply_quality(p,n,lib.get('image_quality'))
        framing=trial.split(policy['first_prefix']+', '+lib['camera']['first_interaction']+', '+camera)
        framing.extend(trial.split(lib['camera_angle'].get(g.get('camera_angle','unspecified'),'')))
        if 'gaze' in selected and single.visible('gaze',distance):framing=[t for t in framing if t.casefold() not in set(policy['framing_remove']['gaze'])]
        if 'head_angle' in selected and single.visible('head_angle',distance):framing=[t for t in framing if t.casefold() not in policy['framing_remove']['head_angle']]
        p=framing+p
        p=trial.split(unique(p))
        p=[t for t in p if t.casefold() not in (solo_exclude-{policy['full_body_tag']} if distance=='全身' else solo_exclude)]
        conflicts=set(policy['first_negative_remove'])
        if distance!='全身':conflicts|=crop_neg
        else:n.extend(policy['crop_negative'])
        n=[t for t in n if t.casefold() not in conflicts or t.casefold() in protected_n]
        n.extend(policy['first_negative_add'])
        if distance=='顔アップ':n.extend(policy['face_negative_add'])
        g.pop('b',None);g.pop('b_profile',None);g.pop('b_genes',None)
        g['interaction']='対面'
    p=[t for t in p if t.casefold() not in policy['redundant'] or t.casefold() in protected_p]
    p.extend(safety.get('positive_add',[]));n.extend(safety.get('negative_add',[]))
    return g,unique(p),unique(n)
