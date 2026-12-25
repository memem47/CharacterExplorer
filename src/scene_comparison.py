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
from paths import ROOT,workflow_path

CODES='ABCDEF'
LABELS={'A':'基準','B':'Stepsのみ低減','C':'中解像度・32 Steps','D':'標準解像度・32 Steps','E':'全身構図','F':'人物詳細追加'}
DEFAULT_DETAIL='finely detailed garment seams, intricate fabric texture, refined costume embroidery, subtle facial details'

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

def plan(s,n=10,detail_a=DEFAULT_DETAIL,detail_b=DEFAULT_DETAIL,root=ROOT):
    if type(n) is not int or not 1<=n<=100:raise ValueError('比較Seed数は1～100')
    if not (detail_a.strip() or detail_b.strip()):raise ValueError('F条件の追加特徴を入力してください')
    root=Path(root);s=copy.deepcopy(s);lib=se.definitions(root);se.validate(s,lib)
    for k in ('上半身','左右・全身'):
        if k not in lib['composition']:raise ValueError('比較には構図「'+k+'」が必要です')
    # Freeze the common composition selection; the comparison alone changes it.
    s['composition']=['上半身']
    config=settings.resolve(root);base=engine.load_json(workflow_path(root,config['workflow']));engine.assert_nodes(base)
    base['11']['inputs'].update(width=s['width'],height=s['height'],batch_size=1)
    _,ultra=quality.effective(config,base,'ultra')
    u=ultra['11']['inputs'];table=conditions(u['width'],u['height'],ultra['14']['inputs']['steps'])
    safety=settings.prompt_definition(root,'safety')
    # Comparison-only neutral wording, independent of local gender-specific duel wording.
    if '剣戟' in lib['interaction']:lib['interaction']['剣戟']='two opponents clash swords, crossed blades, dynamic sword duel'
    search=int(s['seed']) if s['seed']!='' else secrets.randbits(64);rng=random.Random(search)
    folder=image_store.directory(root);run=image_store.run_id();names=image_store.names(folder,run,n*6)
    rows=[];plans=[]
    for group in range(1,n+1):
        common=se.sample(s,lib,rng,root);common['cfg']=rng.choice(config['cfg'])
        for code,width,height,g in variants(common,table,detail_a,detail_b):
            name=names[len(plans)];pos,neg=se.prompt(g,lib,safety)
            w=copy.deepcopy(base);w['11']['inputs'].update(width=width,height=height)
            w['3']['inputs']['text']=pos;w['4']['inputs']['text']=neg
            w['14']['inputs'].update(seed=g['seed'],cfg=g['cfg'],steps=g['steps'])
            w,qi=quality.finalize(config,w);engine.configure_output(w,config,'SceneComparison/'+run+'/'+name)
            m=dict(image=name+'.png',status='planned',asset_type='scene',art_style='normal',
                   quality='comparison',genes=g,seed=g['seed'],cfg=g['cfg'],steps=g['steps'],rating=None,
                   variant_label=f'比較 {code} | Seed組 {group:02d} | {LABELS[code]}',
                   comparison_group=group,comparison_condition=code,positive_prompt=pos,negative_prompt=neg,
                   api_workflow=w,checkpoint=w['17']['inputs']['ckpt_name'],width=width,height=height,
                   quality_details=qi,search_seed=search,signature=explorer.signature(w),run_id=run,
                   temp_cleanup=engine.temp_cleanup.policy(config))
            plans.append(m)
            rows.append({k:copy.deepcopy(m[k]) for k in ('image','comparison_group','comparison_condition','seed','cfg','steps','width','height','checkpoint','genes','positive_prompt','negative_prompt')})
    manifest=dict(config=config,scene_settings=s,prompts={'scene_explorer':lib,'safety':safety},
                  slots=names,requested_count=len(plans),search_seed=search,planning_complete=False,
                  comparison={'seed_count':n,'conditions':table,'labels':LABELS,'detail_a':detail_a,'detail_b':detail_b,'rows':rows})
    p=folder/'runs'/(run+'.json');engine.save_json(p,manifest)
    for m in plans:engine.save_json(folder/(Path(m['image']).stem+'.json'),m)
    manifest['planning_complete']=True;engine.save_json(p,manifest)
    return folder,plans,config,run

def latest(root=ROOT):
    folder=image_store.directory(root)
    for p in sorted((folder/'runs').glob('*.json'),reverse=True):
        m=engine.load_json(p)
        if m.get('comparison') and m.get('planning_complete'):return p.stem
    raise ValueError('比較実験がありません')

def report(run,root=ROOT):
    from PIL import Image,ImageDraw
    root=Path(root);folder=image_store.directory(root)
    if Path(run).name!=run:raise ValueError('Invalid run ID')
    output=root/'reports'/'scene_comparison'/run;output.mkdir(parents=True,exist_ok=True)
    manifest=engine.load_json(folder/'runs'/(run+'.json'));comparison=manifest['comparison']
    rows=[]
    for planned in comparison['rows']:
        r=copy.deepcopy(planned);p=folder/(Path(r['image']).stem+'.json')
        # Copy only a temporary in-memory image while deletion/publication is excluded.
        with record_lock.hold(folder):
            current=engine.load_json(folder/'runs'/(run+'.json'))
            deleted=p.stem in current.get('deleted_slots',[])
            m=engine.load_json(p) if p.is_file() else {}
            r.update(status='deleted' if deleted else m.get('status','missing'),rating=m.get('rating'),
                     generation_seconds=m.get('generation_seconds'),error=m.get('error'))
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
        sheet=Image.new('RGB',(3*660,2*520),'white');draw=ImageDraw.Draw(sheet)
        for i,r in enumerate(x for x in rows if x['comparison_group']==group):
            x=(i%3)*660;y=(i//3)*520
            draw.text((x+10,y+8),f"{r['comparison_condition']} | {r['width']}x{r['height']} | {r['steps']} steps | seed {r['seed']} | {r['status']}",fill='black')
            if r['available']:
                im=r.pop('_thumb');sheet.paste(im,(x+(660-im.width)//2,y+30+(480-im.height)//2))
            else:draw.text((x+10,y+60),'No available image',fill='black')
        name=f'group_{group:03d}.jpg';sheet.save(output/name,quality=90);sheets.append(name)
    summary={}
    for code in CODES:
        group=[r for r in rows if r['comparison_condition']==code]
        times=[r['generation_seconds'] for r in group if r['available'] and isinstance(r['generation_seconds'],(int,float))]
        scores=[r['rating'] for r in group if r['available'] and isinstance(r['rating'],(int,float))]
        summary[code]=dict(planned=len(group),available=sum(r['available'] for r in group),
                           deleted=sum(r['status']=='deleted' for r in group),rated=len(scores),
                           mean_seconds=statistics.mean(times) if times else None,mean_rating=statistics.mean(scores) if scores else None)
    engine.save_json(output/'report.json',dict(run_id=run,search_seed=manifest['search_seed'],comparison={k:v for k,v in comparison.items() if k!='rows'},summary=summary,rows=rows,sheets=sheets))
    lines=['# SceneExplorer 比較実験',f'実験ID: {run}',f'探索Seed: {manifest["search_seed"]}',
           '同じSeed組では人物・背景・画風・相互作用・CFGを共通化。Fだけ人物詳細を追加。解像度変更は同一Seedでも画素配置を変え得る。',
           '評価は手動の総合1～5のみ。未評価は集計対象外。顔品質などの自動判定は行っていない。','',
           '|条件|生成可能画像/計画|削除|平均生成秒|評価済数|平均評価|','|---|---:|---:|---:|---:|---:|']
    fmt=lambda v:'—' if v is None else f'{v:.2f}'
    for code,q in summary.items():
        lines.append(f"|{code} {LABELS[code]}|{q['available']}/{q['planned']}|{q['deleted']}|{fmt(q['mean_seconds'])}|{q['rated']}|{fmt(q['mean_rating'])}|")
    lines+=['','## 画像比較（Seed組ごと）']+[f'![{name}]({name})' for name in sheets]+['','## 手動所見','顔品質：','人物再現性：','相互作用：','構図：','画風：','総合：','','ChatGPTへ report.json と group_*.jpg を添付してください。個人用プロンプトと画像を含むため、共有前に内容を確認してください。']
    (output/'report.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    return output

def generate(s,n,detail_a,detail_b,stop=None,on_progress=None,on_gpu=None,on_image_saved=None,root=ROOT):
    from power import prevent_sleep
    folder=image_store.directory(root)
    with engine.run_lock(folder):
        folder,plans,c,run=plan(s,n,detail_a,detail_b,root)
        try:
            with prevent_sleep(c.get('prevent_idle_sleep',True)):
                engine._execute_plans(c['server'],folder,plans,c['timeout_seconds'],stop,on_progress,c.get('gpu_cooling'),on_gpu,on_image_saved)
        finally:output=report(run,root)
    return output
