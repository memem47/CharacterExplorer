"""Multi-seed blind preference study. Local-only results."""
import copy,random,uuid,datetime,itertools
from pathlib import Path
import settings,engine
import style_explorer as se

POS='1girl, solo, adult woman, full body, standing, front view, looking at viewer, neutral standing pose, arms slightly away from body, both hands visible, feet visible, entire figure visible, centered composition, short dark hair, opaque simple jacket, long trousers, boots, white background, masterpiece, best quality, high score, great score'
NEG='worst quality, low quality, lowres, bad anatomy, extra limbs, extra fingers, multiple characters, cropped, out of frame, cut off head, cut off feet, sitting, lying, dynamic pose, close-up, blurry, text, watermark, camera, action camera, helmet camera, head-mounted device'
HOME=se.HOME/'studies'

def styles_for_study(styles,root=se.ROOT):
    extra=settings.prompt_definition(root,'style_study')
    result={**extra,**styles}
    for rule in result.values():se.validate_rule(rule)
    return result

def seeds(start,count):
    if not 1<=count<=30 or not 0<=start<=2**32-count:raise ValueError('Seed/枚数が範囲外')
    return list(range(start,start+count))

def create(config,base,opts,styles,safety,count,home=HOME):
    engine.assert_nodes(base)
    ss=seeds(opts['seed'],count)
    if any(type(opts[k])!=int or not 64<=opts[k]<=2048 or opts[k]%8 for k in ('width','height')) or not 1<=opts['steps']<=100 or not 0<opts['cfg']<=30:raise ValueError('生成条件が範囲外')
    folder=Path(home)/(datetime.datetime.now().strftime('%Y%m%d_%H%M%S')+'_'+uuid.uuid4().hex[:8])
    folder.mkdir(parents=True)
    plans=[]
    for seed in ss:
        for name,rule in styles.items():
            w=se.effective_workflow(base,{**opts,'seed':seed},rule,safety)
            stem=f'{len(plans)+1:04d}'
            w['16']['inputs']['filename_prefix']='StyleStudy/'+folder.name+'/'+stem
            m=dict(image=stem+'.png',status='planned',variant_label=name,style_rule=rule,seed=seed,cfg=opts['cfg'],steps=opts['steps'],width=opts['width'],height=opts['height'],checkpoint=w['17']['inputs']['ckpt_name'],positive_prompt=w['3']['inputs']['text'],negative_prompt=w['4']['inputs']['text'],api_workflow=w,rating=None)
            engine.save_json(folder/(stem+'.json'),m);plans.append(m)
    engine.save_json(folder/'study.json',dict(options=opts,server=config['server'],styles=styles,seeds=ss,total=len(plans),workflow=base,safety=safety))
    return folder,plans

def rows(folder):
    return [settings.read(p) for p in sorted((p for p in folder.glob('*.json') if p.stem.isdecimal()),key=lambda p:int(p.stem))]

def complete(folder):
    return [m for m in rows(folder) if m.get('status')=='completed' and (folder/m['image']).is_file()]

def merged_styles(old,current):
    """Preserve the identity of every previously evaluated rule."""
    import hashlib,json
    result=copy.deepcopy(old)
    for name,rule in current.items():
        se.validate_rule(rule)
        if name not in result or result[name]==rule:
            result[name]=copy.deepcopy(rule);continue
        digest=hashlib.sha256(json.dumps(rule,sort_keys=True,ensure_ascii=False).encode()).hexdigest()[:12]
        label=f'{name} [改訂 {digest}]'
        if label in result and result[label]!=rule:raise ValueError('画風識別子の衝突')
        result[label]=copy.deepcopy(rule)
    return result

def append_missing(folder,config,base,current,safety):
    """Caller holds run_lock. Use the study's original shared conditions and seeds."""
    folder=Path(folder);study=settings.read(folder/'study.json')
    if study['server']!=config['server']:raise ValueError('元のStudyとComfyUI接続先が異なります')
    opts=study['options'];ss=study['seeds'];old=rows(folder)
    styles=merged_styles(study['styles'],current)
    base=study.get('workflow',base)
    # Older studies did not record the base workflow. Verify reconstruction against all saved plans.
    # Never silently change the shared generation conditions or common safety tags.
    recorded=study.get('safety',safety)
    if any(t not in recorded.get(k,[]) for k in ('positive_add','negative_add') for t in safety.get(k,[])):
        raise ValueError('共通制約が更新されています。新規Studyで生成してください')
    engine.assert_nodes(base)
    for m in old:
        expected=se.effective_workflow(base,{**opts,'seed':m['seed']},m['style_rule'],recorded)
        if se.workflow_key(expected)!=se.workflow_key(m['api_workflow']):
            raise ValueError('元の生成条件を復元できません: '+m['image'])
    by_key={}
    for m in old:
        key=(m['variant_label'],m['seed'])
        if key in by_key:raise ValueError('同一画風・Seedの重複記録: '+m['image'])
        by_key[key]=m
    # Preserve all numbered identifiers, including missing files referenced by votes.
    occupied=[int(p.stem) for p in folder.iterdir() if p.stem.isdecimal()]
    vote_path=folder/'votes.json'
    if vote_path.exists():
        for pair in settings.read(vote_path)['pairs']:
            occupied.extend(int(Path(x).stem) for x in pair if Path(x).stem.isdecimal())
    next_id=max(occupied,default=0)+1
    plans=[];writes=[]
    for seed in ss:
        for name,rule in styles.items():
            m=by_key.get((name,seed))
            w=se.effective_workflow(base,{**opts,'seed':seed},rule,recorded)
            if m is not None:
                if se.workflow_key(w)!=se.workflow_key(m['api_workflow']):raise ValueError('画風記録が一致しません: '+m['image'])
                image=folder/m['image']
                if m.get('status')=='completed' and image.is_file():continue
                if image.exists():raise ValueError('未確定のPNGが存在します: '+m['image'])
                m=copy.deepcopy(m)
                pid=m.get('prompt_id')
                if pid:
                    history=engine.request(config['server'],'/history/'+pid).get(pid)
                    if history is not None:
                        if history.get('status',{}).get('status_str')=='error':m.pop('prompt_id',None)
                    else:
                        q=engine.request(config['server'],'/queue')
                        active=[entry[1] for k in ('queue_running','queue_pending') for entry in q.get(k,[]) if len(entry)>1]
                        if pid not in active:
                            if m.get('status')=='completed':
                                # Previously completed, but PNG was deleted and server history expired.
                                m.pop('prompt_id',None)
                            else:raise ValueError('送信済み処理の結果不明: '+m['image'])
                elif m.get('status') not in ('planned','cancelled','completed'):
                    raise ValueError('送信結果不明のため再送信しません: '+m['image'])
                m['status']='planned'
            else:
                stem=f'{next_id:04d}';next_id+=1
                w['16']['inputs']['filename_prefix']='StyleStudy/'+folder.name+'/'+stem
                m=dict(image=stem+'.png',status='planned',variant_label=name,style_rule=rule,seed=seed,cfg=opts['cfg'],steps=opts['steps'],width=opts['width'],height=opts['height'],checkpoint=w['17']['inputs']['ckpt_name'],positive_prompt=w['3']['inputs']['text'],negative_prompt=w['4']['inputs']['text'],api_workflow=w,rating=None)
            writes.append(m);plans.append(m)
    study.update(styles=styles,workflow=base,safety=recorded,total=len(styles)*len(ss))
    # Publish definitions before new plans so a concurrent reader can resolve labels.
    engine.save_json(folder/'study.json',study)
    for m in writes:engine.save_json(folder/(Path(m['image']).stem+'.json'),m)
    return plans

def pairs(items,random_seed=42):
    # Same seed, different styles. Balanced round-robin schedule; shuffle left/right.
    rng=random.Random(random_seed);groups={}
    for m in items:groups.setdefault(m['seed'],[]).append(m)
    out=[]
    for group in groups.values():
        group=sorted(group,key=lambda m:m['variant_label']);rng.shuffle(group)
        for a,b in itertools.combinations(group,2):
            if a['variant_label']==b['variant_label']:continue
            pair=[a['image'],b['image']]
            if rng.random()<.5:pair.reverse()
            out.append(pair)
    rng.shuffle(out)
    return out

def extend_pairs(state,items):
    """Append new comparisons without moving existing pairs or their votes."""
    seen={tuple(sorted(p)) for p in state['pairs']}
    new=[]
    for pair in pairs(items):
        key=tuple(sorted(pair))
        if key not in seen:
            seen.add(key);new.append(pair)
    # Keep voted pairs (including temporarily missing images) and filter unavailable unvoted pairs.
    available={m['image'] for m in items}
    n=len(state['votes'])
    prefix=state['pairs'][:n]
    pending=[p for p in state['pairs'][n:] if all(x in available for x in p)]
    return dict(pairs=prefix+pending+new,votes=list(state['votes']))

def report(folder,state):
    study=settings.read(folder/'study.json');items={m['image']:m for m in complete(folder)}
    scores={n:dict(wins=0,losses=0,draws=0,skipped=0) for n in study['styles']}
    votes=[]
    for pair,result in zip(state['pairs'],state['votes']):
        if any(p not in items for p in pair):continue
        a,b=[items[p] for p in pair];x,y=scores[a['variant_label']],scores[b['variant_label']]
        if result=='left':x['wins']+=1;y['losses']+=1
        elif result=='right':y['wins']+=1;x['losses']+=1
        elif result=='draw':x['draws']+=1;y['draws']+=1
        else:x['skipped']+=1;y['skipped']+=1
        votes.append(dict(left=a['variant_label'],right=b['variant_label'],seed=a['seed'],left_image=pair[0],right_image=pair[1],result=result))
    for n,s in scores.items():
        s['comparisons']=s['wins']+s['losses']+s['draws']
        s['preference_rate']=(s['wins']+.5*s['draws'])/s['comparisons'] if s['comparisons'] else None
    data=dict(study=study,completed_images=len(items),scheduled_pairs=len(state['pairs']),votes=votes,scores=scores)
    engine.save_json(folder/'report.json',data)
    return data
