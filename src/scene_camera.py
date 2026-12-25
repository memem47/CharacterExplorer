"""Camera-specific prompt policies shared by preview, normal generation and trial 4."""
import copy
import scene_prompt_trial as trial
import scene_single as single

MODES={'third':'三人称（2人）','first':'一人称（1人）'}
DISTANCES={'third':('胸上','腰上','膝上','全身','広め全身'),'first':('顔アップ','胸上','腰上','全身')}
SIZES={'third':(1536,1024),'first':(1024,1536)}
CODES={'third':'STUVW','first':('X','Y','Z','AA')}
REDUNDANT={'finely drawn facial features','well-defined facial features','high score','great score','studio-like clean white backdrop'}
SOLO_EXCLUDE={'full body','full character illustration','standing','front view','simple composition','studio character design presentation','neutral white lighting','futuristic game character','clean lineart','cel shading','plain background','game asset','character base','clean silhouette'}
CROP_NEG={'cropped','out of frame'}

def validate_definition(rule):
    # Older local overrides remain valid; fill only the newly introduced shot.
    rule=copy.deepcopy(rule)
    first=rule.get('shots',{}).get('first')
    if isinstance(first,dict):first.setdefault('全身','full body, head to toe, entire figure visible, feet visible, subject filling the frame')
    for mode,distances in DISTANCES.items():
        if not isinstance(rule.get('shots',{}).get(mode),dict) or any(not isinstance(rule['shots'][mode].get(d),str) or not rule['shots'][mode][d].strip() for d in distances):
            raise ValueError('scene_camera.json: missing camera definition '+mode)
    if not isinstance(rule.get('first_interaction'),str) or not rule['first_interaction'].strip():raise ValueError('scene_camera.json: missing first_interaction')
    return rule

def normalize(s):
    mode=s.get('shot_mode','third')
    if mode not in MODES:mode='third'
    distance=s.get('camera_distance')
    if distance not in DISTANCES[mode]:
        distance='全身' if mode=='third' and any('全身' in x for x in s.get('composition',[])) else '腰上' if mode=='third' else '胸上'
    s.update(shot_mode=mode,camera_distance=distance,width=SIZES[mode][0],height=SIZES[mode][1],quality='standard')
    return s

def unique(tags):
    return ', '.join(dict.fromkeys(tags))

def build(g,lib,safety,prompt,edits,apply_quality):
    g=copy.deepcopy(g);mode=g.get('shot_mode','third');distance=g.get('camera_distance','腰上')
    protected_p={t.casefold() for t in safety.get('positive_add',[])}
    protected_n={t.casefold() for t in safety.get('negative_add',[])}
    camera=lib['camera']['shots'][mode][distance]
    close=distance in ('顔アップ','胸上','腰上')
    roles=('a',) if mode=='first' else ('a','b')
    for role in roles:
        if close:g[role]=trial.compact(g[role])
        g[role]=unique({'girl':'adult woman','boy':'adult man'}.get(t.casefold(),t) for t in trial.split(g[role]))
    if mode=='third':
        adjusted=copy.deepcopy(lib);adjusted['composition'][g['composition']]=camera
        if distance in ('全身','広め全身') and g['interaction']=='剣戟':
            adjusted['interaction']['剣戟']='two opponents in a sword duel, stable combat stances, each holding a sword'
        g.pop('single_selected',None)
        pos,neg=prompt(g,adjusted,safety)
        p=trial.split(pos);n=trial.split(neg)
        conflicts={'solo','single character','1girl','1boy','multiple characters'}
        if close or distance=='膝上':conflicts|=CROP_NEG
        else:
            n.extend(['cropped','out of frame'])
        n=[t for t in n if t.casefold() not in conflicts or t.casefold() in protected_n]
    else:
        base=lib['single_base']
        p=[t for t in base['positive'] if t.casefold() not in SOLO_EXCLUDE]
        n=list(base['negative'])
        selected=g.get('single_selected',dict.fromkeys(single.DEFAULT_ON,True))
        quality_tags={'detailed eyes','masterpiece','best quality','high score','great score'}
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
            n=[t for t in n if t.casefold() not in {'bad hands','extra fingers','missing fingers','extra arms','extra legs','extra limbs','missing limbs','bad feet','bad proportions','malformed body'}]
        else:p=trial.split(g['a'])+p
        g['single_prompt_trace']=single.apply(p,n,selected,lib['single_rules'],distance)
        if 'lighting' in selected:p.extend(trial.split(lib['lighting'][g['lighting']]))
        n.extend(trial.split(g.get('negative_extra','')))
        for axis in ('background','style'):
            if axis in selected:
                edits(p,lib[axis][g[axis]],'positive');edits(n,lib[axis][g[axis]],'negative')
        if 'image_quality' in selected:
            p.extend(t for t in base['positive'] if t.casefold() in quality_tags)
            apply_quality(p,n,lib.get('image_quality'))
        framing=trial.split('solo, '+lib['camera']['first_interaction']+', '+camera)
        if 'gaze' in selected and single.visible('gaze',distance):framing=[t for t in framing if t.casefold() not in {'looking at viewer','direct eye contact'}]
        if 'head_angle' in selected and single.visible('head_angle',distance):framing=[t for t in framing if t.casefold()!='facing viewer']
        p=framing+p
        p=trial.split(unique(p))
        p=[t for t in p if t.casefold() not in (SOLO_EXCLUDE-{'full body'} if distance=='全身' else SOLO_EXCLUDE)]
        conflicts={'solo','single character','1girl','1boy'}
        if distance!='全身':conflicts|=CROP_NEG
        else:n.extend(['cropped','out of frame'])
        n=[t for t in n if t.casefold() not in conflicts or t.casefold() in protected_n]
        n.extend(['multiple characters','extra person','duplicate character','text','watermark','dialogue box','game interface','speech bubble','subtitles'])
        if distance=='顔アップ':n.append('cropped face')
        g.pop('b',None);g.pop('b_profile',None);g.pop('b_genes',None)
        g['interaction']='対面'
    p=[t for t in p if t.casefold() not in REDUNDANT or t.casefold() in protected_p]
    p.extend(safety.get('positive_add',[]));n.extend(safety.get('negative_add',[]))
    return g,unique(p),unique(n)
