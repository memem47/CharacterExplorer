"""Paired A-F experiments, immutable generation plans and local review reports."""
import copy
import random
import secrets
import statistics
from pathlib import Path
import engine
import explorer
import image_store
import private_png
import quality
import record_lock
import scene_explorer as se
import settings
import scene_prompt_trial as trial
import scene_camera as camera
import scene_hand_trial as hand_trial
import structure_review
import study_structure
from paths import ROOT,workflow_path

CODES='ABCDEF'
LABELS={'A':'基準','B':'Stepsのみ低減','C':'中解像度・32 Steps','D':'標準解像度・32 Steps','E':'全身構図','F':'人物詳細追加'}


def conditions(w,h,steps):
    return dict(A=(w,h,steps,'上半身',False),B=(w,h,32,'上半身',False),
                C=(1536,1024,32,'上半身',False),D=(1216,832,32,'上半身',False),
                E=(w,h,steps,'左右・全身',False),F=(w,h,steps,'上半身',True))

def variants(g,table,detail_a,detail_b):
    for code in CODES:
        width,height,steps,composition,detailed=table[code]
        genes=copy.deepcopy(g);genes['composition']=composition;genes['steps']=steps
        if detailed:
            for role,extra in (('a',detail_a),('b',detail_b)):
                if extra.strip():genes[role]+=', '+extra.strip()
        yield code,width,height,genes

def camera_check_cases():
    return [(code,mode,distance,*camera.SIZES[mode])
            for mode in ('third','first')
            for code,distance in zip(camera.CODES[mode],camera.DISTANCES[mode])]

def plan(s,n=10,detail_a=None,detail_b=None,root=ROOT,experiment=4):
    if type(n) is not int or not 1<=n<=100:raise ValueError('比較Seed数は1～100')
    if experiment not in (1,2,3,4,5,6):raise ValueError('Unknown comparison experiment')
    root=Path(root);s=copy.deepcopy(s);lib=se.definitions(root)
    if detail_a is None:detail_a=lib['policy']['legacy_trial']['default_detail']
    if detail_b is None:detail_b=lib['policy']['legacy_trial']['default_detail']
    if experiment==1 and not (detail_a.strip() or detail_b.strip()):raise ValueError('F条件の追加特徴を入力してください')
    if experiment==6:
        distance=s.get('hand_distance','腰上')
        if distance not in ('腰上','全身'):raise ValueError('手・剣比較は腰上または全身')
        s.update(shot_mode='third',camera_distance=distance,width=1536,height=1024,quality='standard',interaction=['剣戟'])
    s=se.normalize_state(s,lib)
    se.validate(s,lib)
    # Comparisons keep fixed experimental conditions, regardless of normal random settings.
    if experiment==5:
        s.update(shot_mode='third',camera_distance='腰上',width=1536,height=1024)
        se.validate(s,lib)
    elif len(camera.mode_candidates(s))!=1:raise ValueError('比較実験は視点を1つ選択するか全視点一括を使用してください')
    else:s['shot_mode']=camera.mode_candidates(s)[0]
    if experiment in (4,5):s['camera_distance']='腰上'
    if experiment in (1,2,3):
        lib['composition']=copy.deepcopy(lib['framing']['legacy_composition'])
        s['camera_angle']=['unspecified']
    if experiment not in (4,5) and s.get('shot_mode','third')!='third':raise ValueError('旧比較は三人称専用です')
    for k in (('上半身','左右・全身') if experiment==1 else ('上半身',) if experiment in (2,3) else ()):
        if k not in lib['composition']:raise ValueError('比較には構図「'+k+'」が必要です')
    if experiment==4 and s.get('shot_mode')=='first':
        se.validate(dict(s,camera_distance='腰上'),lib)
    # Legacy experiments require their original composition; modern comparisons
    # sample the selected composition once per paired seed group.
    if experiment in (1,2,3):s['composition']=['上半身']
    config=settings.resolve(root);base=engine.load_json(workflow_path(root,config['workflow']));engine.assert_nodes(base)
    base['11']['inputs'].update(width=s['width'],height=s['height'],batch_size=1)
    if experiment==1:
        _,ultra=quality.effective(config,base,'ultra')
        u=ultra['11']['inputs'];table=conditions(u['width'],u['height'],ultra['14']['inputs']['steps']);labels=LABELS
    elif experiment==6:
        labels=hand_trial.LABELS;codes=list(labels)
        table={code:(1536,1024,32,s['camera_distance'],False) for code in codes}
    elif experiment==5:
        check_cases=camera_check_cases();codes=[c[0] for c in check_cases]
        labels={code:camera.MODES[mode]+' '+distance for code,mode,distance,_,_ in check_cases}
        table={code:(width,height,32,distance,False) for code,mode,distance,width,height in check_cases}
        s.update(shot_mode='third',camera_distance='腰上',width=1536,height=1024)
        se.validate(s,lib)
    elif experiment==4:
        mode=s.get('shot_mode','third');codes=camera.CODES[mode]
        labels=dict(zip(codes,camera.DISTANCES[mode]))
        table={code:(*camera.SIZES[mode],32,distance,False) for code,distance in labels.items()}
    else:
        codes,labels=(trial.CODES,trial.LABELS) if experiment==2 else (trial.THIRD_CODES,trial.THIRD_LABELS)
        table={code:(1536,1024,32,'上半身',False) for code in codes}
    safety=settings.prompt_definition(root,'safety')
    # Use the same interaction definition as normal generation.
    search=int(s['seed']) if s['seed']!='' else secrets.randbits(64);rng=random.Random(search)
    folder=image_store.directory(root);run=image_store.run_id();names=image_store.names(folder,run,n*len(table))
    rows=[];plans=[]
    for group in range(1,n+1):
        common=se.sample(s,lib,rng,root,include_wider=experiment in (4,5));common['cfg']=rng.choice(config['cfg']) if experiment==1 else 5.0
        cases=variants(common,table,detail_a,detail_b) if experiment==1 else ((code,table[code][0],table[code][1],dict(common,steps=32)) for code in codes)
        for code,width,height,g in cases:
            name=names[len(plans)]
            if experiment==1:pos,neg=se.prompt(g,lib,safety)
            elif experiment==2:g,pos,neg=trial.prompt_variant(code,g,lib,safety,se.prompt)
            elif experiment==3:g,pos,neg=trial.third_variant(code,g,lib,safety,se.prompt)
            else:
                if experiment==5:
                    g['shot_mode']='third' if code in camera.CODES['third'] else 'first'
                    g['camera_distance']=table[code][3]
                elif experiment==6:g['camera_distance']=table[code][3]
                else:g['camera_distance']=labels[code]
                g,pos,neg=se.camera_prompt(g,lib,safety,apply_hand_policy=(experiment!=6))
                if experiment==6:pos,neg=hand_trial.variant(code,pos,neg,g,lib['policy'])
            w=copy.deepcopy(base);w['11']['inputs'].update(width=width,height=height)
            w['3']['inputs']['text']=pos;w['4']['inputs']['text']=neg
            w['14']['inputs'].update(seed=g['seed'],cfg=g['cfg'],steps=g['steps'])
            regional=None
            if code=='L':w,regional=trial.regional(w,g,lib,safety,se.prompt);pos=regional['global']
            w,qi=quality.finalize(config,w);engine.configure_output(w,config,'SceneComparison/'+run+'/'+name)
            m=dict(image=name+'.png',status='planned',asset_type='scene',art_style='normal',
                   quality='comparison',genes=g,seed=g['seed'],cfg=g['cfg'],steps=g['steps'],rating=None,
                   variant_label=f'比較 {code} | Seed組 {group:02d} | {labels[code]}',
                   comparison_group=group,comparison_condition=code,positive_prompt=pos,negative_prompt=neg,
                   api_workflow=w,checkpoint=w['17']['inputs']['ckpt_name'],width=width,height=height,
                   quality_details=qi,search_seed=search,signature=explorer.signature(w),run_id=run,
                   temp_cleanup=engine.temp_cleanup.policy(config))
            if regional:m['regional_conditioning']=regional
            plans.append(m)
            rows.append({k:copy.deepcopy(m[k]) for k in ('image','comparison_group','comparison_condition','seed','cfg','steps','width','height','checkpoint','genes','positive_prompt','negative_prompt')})
            if regional:rows[-1]['regional_conditioning']=regional
    manifest=dict(config=config,scene_settings=s,prompts={'scene_explorer':lib,'safety':safety},
                  slots=names,requested_count=len(plans),search_seed=search,planning_complete=False,
                  comparison={'experiment':experiment,'seed_count':n,'conditions':table,'labels':labels,'detail_a':detail_a,'detail_b':detail_b,'rows':rows})
    p=folder/'runs'/(run+'.json');engine.save_json(p,manifest)
    for m in plans:engine.save_json(folder/(Path(m['image']).stem+'.json'),m)
    manifest['planning_complete']=True;engine.save_json(p,manifest)
    return folder,plans,config,run

def latest(root=ROOT,experiment=None):
    folder=image_store.directory(root)
    for p in sorted((folder/'runs').glob('*.json'),reverse=True):
        m=engine.load_json(p)
        if m.get('comparison') and m.get('planning_complete') and (experiment is None or m['comparison'].get('experiment')==experiment):return p.stem
    raise ValueError('比較実験がありません')

def experiment_description(experiment):
    descriptions={
        1:'同じSeed組では人物・背景・画風・相互作用・CFGを共通化。Fだけ人物詳細を追加。解像度変更は同一Seedでも画素配置を変え得る。',
        2:'G～Lは1536×1024、32 Steps、CFG 5固定。G基準、H矛盾除去、I/J/K/LはHから個別変更。Lは標準ComfyUI領域条件付け（左右固定）。',
        3:'M～Rは1536×1024、32 Steps、CFG 5固定。M簡略基準、Nタグ、O腰上、P両方、Q左右位置、R共通タグ簡略。',
        4:'第4回：視点別カメラ距離比較。三人称S～W、一人称X～Z（新規計画はAA全身も含む）。32 Steps / CFG 5固定。距離に応じたタグ調整を含む。',
        5:'全視点確認：三人称S～Wと一人称X～Z（新規計画はAA全身も含む）を同じSeed組で生成。人物Aを共用、一人称は人物Bを除外。',
        6:'第5回 AB～AG：手指・剣保持比較。三人称剣戟、腰上または全身、1536×1024 / 32 Steps / CFG 5固定。',
        7:'画風厳選：標準画風全種類×顔アップ・剣戟・全身。各Seed組・題材内は画風以外固定。評価は好みのみ。構造/忠実性は画像を見て別途判定。',
        8:'第2回画風厳選：T01～T12。三人称の人数制御条件は全画風で固定。',
        9:'人数制御予備実験：C01～C06、セル画固定、剣戟・全身。好みではなく人数・構図・剣の忠実性を画像から別途判定。',
        10:'第3回画風厳選：U01～U12、単独人物の顔・腰上・全身。好みと構造は独立評価。',
        11:'第4回画風厳選：登録キャラ1名、V01～V04、頭部と肩・全身紹介絵。好みと構造は独立評価。',
        12:'第5回画風厳選：複数登録キャラ、W01～W07、頭部と肩・全身、白背景制御共通。',
        13:'第6回画風厳選：X01～X08、T12の描画要素別比較、複数キャラ・頭部と肩・全身。立位制御共通。',
        14:'第7回画風厳選：Y01～Y08、T12の描画要素融合とパステル指定削除。第6回と同じ構図条件。',
        15:'姿勢第1回：Y08固定、P01～P08、プロンプトのみの接地・姿勢比較。',
        16:'口形状比較：登録時の外見、Positive修正、Negative追加。',
        17:'Juggernaut XL v9：清楚・盛れ・自然写実、頭部と肩・腰上。',
        18:'Juggernaut XL v9：写真対照と理想化3条件、頭部と肩・腰上。',
        19:'姿勢第2回：Y08固定、4姿勢、OpenPoseなし・0.65・1.0。同一Seed/プロンプト。',
        20:'ドット絵アニメ第1回：5姿勢、Y08固定、64/96px、16/32色。'
    }
    return descriptions.get(experiment,'比較実験：詳細は記録された条件を参照。')

def report(run,root=ROOT):
    from PIL import Image,ImageDraw
    root=Path(root);folder=image_store.directory(root)
    if Path(run).name!=run:raise ValueError('Invalid run ID')
    output=root/'reports'/'scene_comparison'/run;output.mkdir(parents=True,exist_ok=True)
    manifest=engine.load_json(folder/'runs'/(run+'.json'));comparison=manifest['comparison']
    rows=[]
    for planned in comparison['rows']:
        r=copy.deepcopy(planned);r['study_experiment']=comparison.get('experiment');p=folder/(Path(r['image']).stem+'.json')
        # Copy only a temporary in-memory image while deletion/publication is excluded.
        with record_lock.hold(folder):
            current=engine.load_json(folder/'runs'/(run+'.json'))
            deleted=p.stem in current.get('deleted_slots',[])
            m=engine.load_json(p) if p.is_file() else {}
            r.update(status='deleted' if deleted else m.get('status','missing'),rating=m.get('rating'),
                     generation_seconds=m.get('generation_seconds'),error=m.get('error'),structure_review=m.get('structure_review'),study_structure_review=m.get('study_structure_review'))
            r['relative_path']='images/'+r['image']
            r['available']=False
            if not deleted and m.get('status')=='completed' and (folder/r['image']).is_file():
                try:
                    with private_png.open_image(folder/r['image']) as im:
                        thumb=im.convert('RGB');thumb.thumbnail((640,480));r['available']=True
                except (OSError,ValueError) as exc:r['error']=str(exc)
        # Contact sheets are explicit local report exports; never plain PNG copies of originals.
        if r['available']:r['_thumb']=thumb
        rows.append(r)
    sheets=[]
    for group in range(1,comparison['seed_count']+1):
        group_rows=[r for r in rows if r['comparison_group']==group]
        if comparison.get('experiment') in (7,8,9,10,11,12,13,14,15,16,17,18,19,20):
            if comparison.get('experiment') in (12,13,14,15,16,17,18,19,20):
                indices=sorted({r['genes']['study_character_index'] for r in group_rows})
                chunks=[(f'char{i:02d}_{subject["id"]}',[r for r in group_rows if r['study_subject']==subject['id'] and r['genes']['study_character_index']==i]) for i in indices for subject in comparison['subjects']]
            else:chunks=[(subject['id'],[r for r in group_rows if r['study_subject']==subject['id']]) for subject in comparison['subjects']]
            pages=[(f'{subject}_{i//9+1:02d}',rs[i:i+9]) for subject,rs in chunks for i in range(0,len(rs),9)]
        else:pages=[('',group_rows)]
        for suffix,page in pages:
            columns=(3 if len(comparison['labels'])==9 else 4) if comparison.get('experiment')==5 else 3
            row_count=max(1,(len(page)+columns-1)//columns)
            sheet=Image.new('RGB',(columns*660,row_count*520),'white');draw=ImageDraw.Draw(sheet)
            for i,r in enumerate(page):
                x=(i%columns)*660;y=(i//columns)*520
                draw.text((x+10,y+8),f"{r['comparison_condition']} | {r['width']}x{r['height']} | seed {r['seed']} | {r['status']} | rating {r['rating'] or '-'}",fill='black')
                if r['available']:
                    im=r.pop('_thumb');sheet.paste(im,(x+(660-im.width)//2,y+30+(480-im.height)//2))
                else:draw.text((x+10,y+60),'No available image',fill='black')
            name=f'group_{group:03d}'+('_'+suffix if suffix else '')+'.jpg'
            sheet.save(output/name,quality=90);sheets.append(name)
    summary={}
    labels=comparison['labels']
    for code in labels:
        group=[r for r in rows if r['comparison_condition']==code]
        times=[r['generation_seconds'] for r in group if r['available'] and isinstance(r['generation_seconds'],(int,float))]
        scores=[r['rating'] for r in group if r['available'] and isinstance(r['rating'],(int,float))]
        summary[code]=dict(planned=len(group),available=sum(r['available'] for r in group),
                           deleted=sum(r['status']=='deleted' for r in group),rated=len(scores),
                           mean_seconds=statistics.mean(times) if times else None,mean_rating=statistics.mean(scores) if scores else None)
        if comparison.get('experiment')==6:summary[code]['structure_review']=structure_review.summary(group)
        if comparison.get('experiment') in (10,11,12,13,14,15,16,17,18,19,20):summary[code]['study_structure']=study_structure.summary(group)
    style_summary={}
    if comparison.get('experiment') in (7,8,9,10,11,12,13,14,15,16,17,18,19,20):
        for style in comparison['styles']:
            rs=[r for r in rows if r['study_style']==style]
            scores=[r['rating'] for r in rs if r['available'] and r['rating'] in (1,2,3,4,5)]
            style_summary[style]={'planned':len(rs),'available':sum(r['available'] for r in rs),'rated':len(scores),'mean_preference':statistics.mean(scores) if scores else None}
            if comparison.get('experiment') in (10,11,12,13,14,15,16,17,18,19,20):style_summary[style]['study_structure']=study_structure.summary(rs)
    character_style_summary=[]
    if comparison.get('experiment') in (12,13,14,15,16,17,18,19,20):
        for name in sorted({r['genes']['character_name'] for r in rows}):
            for style in comparison['styles']:
                for subject in comparison['subjects']:
                    rs=[r for r in rows if r['genes']['character_name']==name and r['study_style']==style and r['study_subject']==subject['id']]
                    scores=[r['rating'] for r in rs if r['available'] and r['rating'] in (1,2,3,4,5)]
                    character_style_summary.append(dict(character=name,style=style,subject=subject['id'],planned=len(rs),rated=len(scores),mean_rating=statistics.mean(scores) if scores else None,structure=study_structure.summary(rs)))
    engine.save_json(output/'report.json',dict(run_id=run,search_seed=manifest['search_seed'],comparison={k:v for k,v in comparison.items() if k!='rows'},summary=summary,style_summary=style_summary,character_style_summary=character_style_summary,rows=rows,sheets=sheets))
    lines=['# SceneExplorer 比較実験',f'実験ID: {run}',f'探索Seed: {manifest["search_seed"]}',
           experiment_description(comparison.get('experiment',1)),
           '好みは1～5、構造は別評価（第3～7回）。未評価は集計対象外。自動画像判定は行っていない。' if comparison.get('experiment') in (10,11,12,13,14,15,16,17,18,19,20) else '評価は手動の総合1～5のみ。未評価は集計対象外。顔品質などの自動判定は行っていない。','',
           '|条件|生成可能画像/計画|削除|平均生成秒|評価済数|平均評価|','|---|---:|---:|---:|---:|---:|']
    fmt=lambda v:'—' if v is None else f'{v:.2f}'
    for code,q in summary.items():
        lines.append(f"|{code} {labels[code]}|{q['available']}/{q['planned']}|{q['deleted']}|{fmt(q['mean_seconds'])}|{q['rated']}|{fmt(q['mean_rating'])}|")
    if comparison.get('experiment')==6:
        lines+=['','## 手・剣の手動評価','判定不能・未評価は正常率の分母に含めない。','|条件|手指 正常/判定済|剣保持 正常/判定済|構造正常/判定済|実用/評価済|','|---|---:|---:|---:|---:|']
        for code,q in summary.items():
            v=q['structure_review'];cells=[str(v[k]['ok'])+'/'+str(v[k]['ok']+v[k]['bad']) for k in ('hands','grip','structure')]
            cells.append(str(v['usable']['ok'])+'/'+str(v['usable']['evaluated']))
            lines.append('|'+code+'|'+'|'.join(cells)+'|')
    if style_summary:
        lines+=['','## 条件別集計（未評価除外）','|画風|評価済/計画|平均|','|---|---:|---:|']
        for style,q in style_summary.items():lines.append(f"|{style}|{q['rated']}/{q['planned']}|{fmt(q['mean_preference'])}|")
    if comparison.get('experiment') in (10,11,12,13,14,15,16,17,18,19,20):
        lines+=['','## 構造評価（好みとは独立）','未評価・判定不能は正常に含めない。','|画風|正常|異常|不明|正常かつ評価済|正常画像平均|','|---|---:|---:|---:|---:|---:|']
        for style,q in style_summary.items():
            v=q['study_structure'];o=v['overall']
            lines.append(f"|{style}|{o['ok']}|{o['bad']}|{o['unknown']}|{v['normal_rated']}|{fmt(v['mean_normal_preference'])}|")
    if character_style_summary:
        lines+=['','## キャラクター・画風・撮影範囲別','|キャラ|画風|範囲|評価済/計画|平均|','|---|---|---|---:|---:|']
        for q in character_style_summary:
            lines.append(f"|{q['character']}|{q['style']}|{q['subject']}|{q['rated']}/{q['planned']}|{fmt(q['mean_rating'])}|")
    lines+=['','## 画像比較（Seed組ごと）']+[f'![{name}]({name})' for name in sheets]+['','## 手動所見','顔品質：','人物再現性：','相互作用：','構図：','画風：','総合：','','ChatGPTへ report.json と group_*.jpg を添付してください。個人用プロンプトと画像を含むため、共有前に内容を確認してください。']
    (output/'report.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    return output

def generate(s,n,detail_a='',detail_b='',stop=None,on_progress=None,on_gpu=None,on_image_saved=None,root=ROOT,experiment=4):
    from power import prevent_sleep
    folder=image_store.directory(root)
    with engine.run_lock(folder):
        folder,plans,c,run=plan(s,n,detail_a,detail_b,root,experiment)
        try:
            with prevent_sleep(c.get('prevent_idle_sleep',True)):
                engine._execute_plans(c['server'],folder,plans,c['timeout_seconds'],stop,on_progress,c.get('gpu_cooling'),on_gpu,on_image_saved)
        finally:output=report(run,root)
    return output
