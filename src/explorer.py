"""CharacterExplorer v0.5: data-driven prompt exploration."""
import argparse,copy,json,random,secrets,hashlib,threading
from pathlib import Path
import engine as old
import pose_genes as pg
from paths import ROOT, workflow_path
import quality
import settings
import anatomy
import action_pose
import assets
import bands
import framing
import details
import body_genes
import profiles
import image_store
import clothing
import scene_genes
import image_quality
import record_lock
CATEGORIES=('color','material','pose','face','hairstyle','haircolor','skincolor','eyecolor','outfit','age','head_ratio','injury','background','equipment','effect','scene')
NUMBERS=('exposure','mechanical','gender','gearquality')
def load_definitions(root=ROOT):
    lib={k:settings.prompt_definition(root,k) for k in ('base','safety','anatomy','action_pose','assets','independent_pose',*CATEGORIES,body_genes.PRESET,*body_genes.KEYS,*NUMBERS,*details.LABELS,'render_style','image_quality')}
    validate_definitions(lib)
    return lib

def load():
    c=settings.resolve(ROOT);lib=load_definitions()
    return scene_genes.migrate(clothing.migrate(body_genes.migrate(c,lib),lib)),lib

def validate_definitions(lib):
    if 'image_quality' in lib:image_quality.validate(lib['image_quality'])
    scene_genes.validate(lib)
    details.validate_definitions(lib)
    body_genes.validate(lib)
    settings.safety_definition(settings.read(settings.REPO/'defaults/prompts/safety.json'),lib['safety'])
    if 'render_style' in lib:
        if not isinstance(lib['render_style'],dict) or not lib['render_style']:raise ValueError('render_style: empty definition')
        for name,rule in lib['render_style'].items():
            if not isinstance(rule,dict) or set(rule)-{'positive_add','positive_remove','negative_add'}:raise ValueError('render_style: invalid rule '+name)
            if any(not isinstance(v,list) or any(not isinstance(t,str) for t in v) for v in rule.values()):raise ValueError('render_style: expected tag lists '+name)
    for k in NUMBERS:bands.validate(lib[k],(bands.mechanical_minimum(lib[k]) if k=='mechanical' else 0))
    bands.validate(lib['anatomy']['bands'],endpoints=True)
    for k in pg.NUM:bands.validate(pg.axis_bands(k,lib.get('independent_pose')))

def edits(tags,rule,kind):
    for t in rule.get(kind+'_remove',[]): tags[:]=[x for x in tags if x!=t]
    for a,b in rule.get(kind+'_replace',{}).items(): tags[:]=[b if x==a else x for x in tags]
    tags.extend(rule.get(kind+'_add',[]))

def prompt(g,lib,mode=None,trace=None,apply_render_style=True):
    pos=list(lib['base']['positive']);neg=list(lib['base']['negative']); rules=[]
    def record(source,before_p,before_n):
        if trace is not None:
            trace.append(dict(source=source,positive_add=[x for x in pos if x not in before_p],positive_remove=[x for x in before_p if x not in pos],negative_add=[x for x in neg if x not in before_n],negative_remove=[x for x in before_n if x not in neg]))
    record('base.json',[],[])
    bp,bn=pos.copy(),neg.copy();image_quality.apply(pos,neg,lib.get('image_quality'));record('image_quality.json',bp,bn)
    anatomy_eff=anatomy.effective(g)
    action=g.get('action_pose','independent')
    body_rules=list(body_genes.applied(g,lib,anatomy_eff))
    clothing_mode=g.get('clothing_mode')
    for k in CATEGORIES:
        if k in scene_genes.DEFAULTS:continue # Applied after style rules.
        if k=='outfit' and clothing_mode=='simple':continue
        if k in ('age','head_ratio','injury') and k not in g:continue
        if anatomy.skip_category(k,anatomy_eff):continue
        if k=='injury':continue # Apply after pose/anatomy normalization.
        if k=='pose' and action!='independent':continue
        if k!='pose' or 'pose_dynamic' not in g: rules.append((k+'.json / '+str(g[k]),lib[k][g[k]]))
    for k in NUMBERS:
        if anatomy.skip_number(k,anatomy_eff):continue
        if k=='exposure' and (clothing_mode=='detailed' or (clothing_mode is None and g.get('outfit')!='legacy')):continue
        if k=='gearquality' and clothing_mode is None and g.get('outfit')=='base_suit':continue
        rules.append((k+'.json / '+bands.name(bands.find(lib[k],g[k],(bands.mechanical_minimum(lib[k]) if k=='mechanical' else 0))),bands.find(lib[k],g[k],(bands.mechanical_minimum(lib[k]) if k=='mechanical' else 0))))
    for source,r in rules:
        bp,bn=pos.copy(),neg.copy();edits(pos,r,'positive');edits(neg,r,'negative');record(source,bp,bn)
    bp,bn=pos.copy(),neg.copy()
    if action=='independent':pg.apply(g,pos,neg,anatomy_eff,lib.get('independent_pose'))
    else:action_pose.apply(action,lib['action_pose'],pos,neg,anatomy_eff)
    record('independent_pose.json / pose_genes.py' if action=='independent' else 'action_pose.json / '+action,bp,bn)
    bp,bn=pos.copy(),neg.copy();anatomy.apply(anatomy_eff,lib['anatomy'],pos,neg);record('anatomy.json / anatomy.py',bp,bn)
    if 'injury' in g and not anatomy.skip_category('injury',anatomy_eff):
        rule=lib['injury'][g['injury']]
        bp,bn=pos.copy(),neg.copy()
        edits(pos,rule,'positive');edits(neg,rule,'negative')
        record('injury.json / '+str(g['injury']),bp,bn)
    for k,n,rule in body_rules:
        bp,bn=pos.copy(),neg.copy()
        # Explicit detail choices override exact conflicting tags in other choices of the same axis.
        for other in lib[k].values():
            for tag in other.get('positive_add',[]):
                if tag not in rule.get('positive_add',[]):pos[:]=[x for x in pos if x!=tag]
        edits(pos,rule,'positive');edits(neg,rule,'negative');record(k+'.json / '+n,bp,bn)
    for k,n,rule in details.applied(g,lib,anatomy_eff):
        bp,bn=pos.copy(),neg.copy();pos.extend(rule.get('positive_add',[]));record(k+'.json / '+n,bp,bn)
    style_name=g.get('render_style','従来の画風')
    if apply_render_style and style_name in lib.get('render_style',{}):
        rule=lib['render_style'][style_name];bp,bn=pos.copy(),neg.copy()
        edits(pos,rule,'positive');edits(neg,rule,'negative')
        record('render_style.json / '+style_name,bp,bn)
    if 'background' in g and 'background' in lib:
        bp,bn=pos.copy(),neg.copy()
        scene_genes.clear_background(pos,neg)
        rule=lib['background'][g['background']]
        edits(pos,rule,'positive');edits(neg,rule,'negative')
        record('background.json / '+g['background'],bp,bn)
    if 'equipment' in g and 'equipment' in lib and scene_genes.equipment_allowed(anatomy_eff):
        bp,bn=pos.copy(),neg.copy()
        rule=lib['equipment'][g['equipment']]
        edits(pos,rule,'positive');edits(neg,rule,'negative')
        if g['equipment']!='なし':
            pos.append('carried equipment matching costume color palette, material and craftsmanship')
        record('equipment.json / '+g['equipment'],bp,bn)
    if 'effect' in g and 'effect' in lib:
        bp,bn=pos.copy(),neg.copy()
        rule=lib['effect'][g['effect']]
        edits(pos,rule,'positive');edits(neg,rule,'negative')
        record('effect.json / '+g['effect'],bp,bn)
    if 'scene' in g and 'scene' in lib:
        bp,bn=pos.copy(),neg.copy()
        rule=lib['scene'][g['scene']]
        edits(pos,rule,'positive');edits(neg,rule,'negative')
        record('scene.json / '+g['scene'],bp,bn)
    bp,bn=pos.copy(),neg.copy()
    rule=settings.safety_definition(settings.read(settings.REPO/'defaults/prompts/safety.json'),lib['safety'])
    edits(pos,rule,'positive');edits(neg,rule,'negative');record('safety.json',bp,bn)
    return ', '.join(dict.fromkeys(pos)),', '.join(dict.fromkeys(neg))

def catalog(folder=None):
    return image_store.catalog(ROOT,folder)

def rate(path,score):
    p=Path(path).resolve();p.relative_to(ROOT)
    with record_lock.hold(p.parent):
        m=old.load_json(p)
        if m.get('status')!='completed' or not (p.parent/m['image']).is_file() or not 1<=score<=5:raise ValueError('Completed image and score 1–5 required')
        m['rating']=score;old.save_json(p,m)

def comparison_values(c,a=None):
    selector=c.get('render_style',{})
    if selector.get('mode')!='all':return None
    if assets.selection(c)[0]!='character' or assets.selection(c)[1]=='pixel':
        raise ValueError('描画タッチallはドット絵以外の人物生成専用です')
    if a is not None and a.evolve:raise ValueError('all比較では進化生成を使用できません')
    vals=list(dict.fromkeys(getattr(a,'render_styles',None) or selector.get('candidates',[])))
    if len(vals)<2:raise ValueError('all比較は2候補以上を選択してください')
    return vals

def comparison_total(target,values):
    if not 1<=target<=10000:raise ValueError('Invalid count')
    n=len(values)
    return ((target+n-1)//n)*n if n else target

def comparison_genes(domains,values,rng,c,lib):
    shared={k:rng.choice(v) for k,v in domains.items() if k!='render_style'}
    shared['seed']=rng.randrange(2**32)
    shared[details.KEY]=details.sample(c,lib,rng)
    return [dict(copy.deepcopy(shared),render_style=v) for v in values]

def domains(a,c,lib):
    comparison_values(c,a)
    kind,style=assets.selection(c)
    if kind!='character':return assets.domains(a,c,lib)
    details.candidates(c,lib)
    cm=clothing.mode(c)
    d={'clothing_mode':[cm]}
    actions=action_pose.domains(c,lib['action_pose'],getattr(a,'action_poses',None))
    independent='independent' in actions
    for k in CATEGORIES:
        if k in scene_genes.DEFAULTS and k not in lib:continue # legacy snapshots
        if k=='outfit' and cm=='simple':continue
        if k=='pose' and (not independent or pg.settings(c)['mode']=='advanced'):continue
        if k=='head_ratio' and style=='chibi4':continue
        s=c.get(k,{'mode':'fixed','value':scene_genes.DEFAULTS.get(k,'指定なし' if k=='age' else 'なし' if k=='injury' else '画風に従う')}); vals=[s['value']] if s['mode']=='fixed' else s['candidates']; override=getattr(a,k+'s',None)
        if override is not None:vals=override
        if not vals or any(x not in lib[k] for x in vals):raise ValueError(f'Invalid candidates: {k}; missing={[x for x in vals if x not in lib[k]]!r}; run python tools/reset_prompt_settings.py to reset prompt definitions and selections')
        if k=='outfit':
            vals=[v for v in vals if v!='legacy']
            if not vals:raise ValueError('詳細設定では衣装種類を選択してください')
        d[k]=vals
    for k,lo,hi in [('exposure',a.low,a.high),('mechanical',a.mech_low,a.mech_high),('gender',getattr(a,'gender_low',None),getattr(a,'gender_high',None)),('gearquality',getattr(a,'gear_low',None),getattr(a,'gear_high',None))]:
        if k=='exposure' and cm=='detailed':continue
        if k=='mechanical' and c.get('anatomy',{}).get('enabled',False):continue
        d[k]=bands.domains(c[k],lib[k],lo,hi,minimum=(bands.mechanical_minimum(lib[k]) if k=='mechanical' else 0),named=True)
    extra=pg.domains(c,lib.get('independent_pose')) if independent else {}
    if extra:d.pop('pose',None);d.update(extra)
    d['action_pose']=actions
    d.update(anatomy.domains(c,lib['anatomy']));d.update(cfg=c['cfg'],steps=c['steps'])
    if style!='pixel':
        s=c.get('render_style',{'mode':'fixed','value':'従来の画風'})
        if s['mode'] not in ('fixed','random','all'):raise ValueError('render_style: invalid mode')
        vals=getattr(a,'render_styles',None)
        if vals is None:vals=[s['value']] if s['mode']=='fixed' else s['candidates']
        if not vals or any(v not in lib.get('render_style',{'従来の画風':{}}) for v in vals):raise ValueError('render_style: invalid candidates')
        # Preserve old random streams when using the default no-op style.
        if vals!=['従来の画風']:d['render_style']=vals
    body_config=copy.deepcopy(c)
    if getattr(a,'body_preset',None):body_genes.apply_preset(body_config,lib,a.body_preset)
    d.update(body_genes.domains(body_config,lib,a))
    return d

def construct_prompt(g,lib,kind,style,full_body=False,portrait_preview=False):
    trace=[]
    if kind=='character':
        effective=dict(g)
        if style=='chibi4':effective.pop('head_ratio',None)
        if style=='pixel':effective.pop('render_style',None)
        p,n=prompt(effective,lib,trace=trace,apply_render_style=style!='pixel')
        pp,nn=assets.character_style(p,n,lib,style)
        trace.append(dict(source='assets.py / '+style,positive_add=[x for x in pp.split(', ') if x not in p.split(', ')],positive_remove=[x for x in p.split(', ') if x not in pp.split(', ')],negative_add=[x for x in nn.split(', ') if x not in n.split(', ')],negative_remove=[]))
    else:
        pp,nn=assets.prompt(g,lib,kind,style)
        trace.append(dict(source='assets.json / gearquality.json / assets.py',positive_add=pp.split(', '),positive_remove=[],negative_add=nn.split(', '),negative_remove=[]))
    if kind=='character' and portrait_preview:
        p,n=pp,nn;pp,nn=framing.portrait(p,n)
        trace.append(dict(source='portrait_preview / framing.py',positive_add=[x for x in pp.split(', ') if x not in p.split(', ')],positive_remove=[x for x in p.split(', ') if x not in pp.split(', ')],negative_add=[x for x in nn.split(', ') if x not in n.split(', ')],negative_remove=[x for x in n.split(', ') if x not in nn.split(', ')]))
    elif kind=='character' and full_body:
        p,n=pp,nn;pp,nn=framing.apply(p,n,True)
        trace.append(dict(source='full_body / framing.py',positive_add=[x for x in pp.split(', ') if x not in p.split(', ')],positive_remove=[x for x in p.split(', ') if x not in pp.split(', ')],negative_add=[x for x in nn.split(', ') if x not in n.split(', ')],negative_remove=[x for x in n.split(', ') if x not in nn.split(', ')]))
    return pp,nn,trace

def preview(c,lib,seed=None):
    a=parser().parse_args([]);d=domains(a,c,lib)
    rng=random.Random(seed);g={k:rng.choice(v) for k,v in d.items()}
    if assets.selection(c)[0]=='character':g[details.KEY]=details.sample(c,lib,rng)
    p,n,trace=construct_prompt(g,lib,*assets.selection(c),full_body=c.get('full_body',False),portrait_preview=quality.selected(c)=='portrait_preview')
    return dict(genes=g,positive_prompt=p,negative_prompt=n,prompt_trace=trace)

def signature(w):
    x=old.normalize_output(copy.deepcopy(w))
    for node in x.values():node.pop('_meta',None)
    return hashlib.sha256(json.dumps(x,sort_keys=True,ensure_ascii=False).encode()).hexdigest()

def plan(a, snapshot=None, stop_event=None, profile_folder=None, profile_data=None):
    c,lib=load() if snapshot is None else copy.deepcopy(snapshot[:2]);
    c.pop('bodytype',None);lib.pop('bodytype',None)
    clothing.migrate(c,lib)
    for change in scene_genes.repair_defaults(c,lib):
        import sys
        print('候補設定の更新: '+change,file=sys.stderr)
    if getattr(a,'pose_preset',None):
        presets=dict(pg.PRESETS)
        if (ROOT/'pose_presets.json').exists(): presets.update(old.load_json(ROOT/'pose_presets.json'))
        if a.pose_preset not in presets: raise ValueError('Unknown pose preset: '+a.pose_preset)
        c['pose_control']={'mode':'advanced','axes':copy.deepcopy(presets[a.pose_preset])}
        if getattr(a,'action_poses',None) is None:c['action_pose']={'mode':'fixed','value':'independent'}
    base=old.load_json(workflow_path(ROOT,c['workflow'])) if snapshot is None else copy.deepcopy(snapshot[2]);old.assert_nodes(base)
    for key in ('asset_type','art_style'):
        if getattr(a,key,None) is not None:c[key]=getattr(a,key)
    if getattr(a,'full_body',None) is not None:c['full_body']=a.full_body
    kind,style=assets.selection(c)
    override=c.get('asset_workflows',{}).get(kind+':'+style)
    if profile_data is not None and override:base=copy.deepcopy(profile_data['asset_workflows'][kind+':'+style])
    else:base=assets.workflow(c,base,ROOT,old.load_json)
    old.assert_nodes(base)
    c,base=quality.effective(c,base,getattr(a,'quality',None))
    if getattr(a,'anatomy_form',None):
        c['anatomy']['enabled']=True
        c['anatomy']['form']={'mode':'fixed','value':a.anatomy_form}
    for key in ('arms','legs','head','neck'):
        value=getattr(a,'anatomy_'+key,None)
        if value is not None:
            c['anatomy']['enabled']=True
            c['anatomy'][key]={'mode':'fixed','value':value}
    c.pop('expression',None);c.pop('refinement_presets',None)
    d=domains(a,c,lib);sweep=comparison_values(c,a);target_count=c['count'] if a.count is None else a.count
    count=comparison_total(target_count,sweep or [])
    if not 0<=a.mutation<=1:raise ValueError('Invalid mutation')
    search=a.search_seed if a.search_seed is not None else c.get('search_seed');search=secrets.randbits(64) if search is None else search;rng=random.Random(search)
    existing=catalog() if a.evolve or (c['avoid_duplicates'] and not a.allow_duplicates) else []
    seen={signature(m['api_workflow']) for _,m in existing if 'api_workflow' in m} if c['avoid_duplicates'] and not a.allow_duplicates else set()
    parents=[(p,m) for p,m in existing if (m.get('rating') or 0)>=a.min_rating and m.get('genes') and m.get('asset_type','character')==kind and m.get('art_style','normal')==style and (m.get('quality')=='portrait_preview')==(c['quality']=='portrait_preview')]
    if profile_folder is not None and a.evolve:
        parents=[(p,m) for p,m in parents if m.get('profile_name')==profile_data['name'] or p.parent==Path(profile_folder)]
    if a.evolve and not parents:raise ValueError('No rated parents')
    manifest={'args':vars(a),'search_seed':search,'config':c,'domains':d,'prompts':lib,'requested_count':count,'planning_complete':False}
    folder=image_store.directory(ROOT)
    run=image_store.run_id()
    names=image_store.names(folder,run,count)
    manifest.update(slots=names,base_api=base,profile_name=profile_data['name'] if profile_data is not None else None)
    manifest_path=folder/'runs'/(run+'.json')
    old.save_json(manifest_path,manifest)
    plans=[]
    # A comparison is an immutable batch, with one shared draw and image seed.
    shared_batch=None
    for i,name in enumerate(names,1):
        if sweep and (i-1)%len(sweep)==0:
            shared_batch=comparison_genes(d,sweep,rng,c,lib)
        # Complete the plan even when stop is requested, so every original seed is resumable.
        for attempt in range(200):
            if shared_batch is not None:g=copy.deepcopy(shared_batch[(i-1)%len(sweep)])
            else:
                g={k:rng.choice(v) for k,v in d.items()};g['seed']=rng.randrange(2**32)
            ps=[];changed=[];gen=0
            if a.evolve:
                ab=rng.choices(parents,weights=[m['rating']**2 for _,m in parents],k=2);ps=[old.rel_to_root(p) for p,_ in ab];gen=max(m.get('generation',0) for _,m in ab)+1
                for k,vals in d.items():
                    inherited=rng.choice(ab)[1]['genes'].get(k)
                    if k in NUMBERS and type(inherited)==int and vals and isinstance(vals[0],str):
                        try:inherited=bands.name(bands.find(lib[k],inherited,(bands.mechanical_minimum(lib[k]) if k=='mechanical' else 0)))
                        except ValueError:pass
                    if inherited in vals and rng.random()>=a.mutation:g[k]=inherited
                    elif inherited!=g[k]:changed.append(k)
                # fresh image seed deliberately preserves diversity
            if kind=='character' and shared_batch is None:
                picked=details.sample(c,lib,rng)
                if a.evolve:
                    inherited=details.inherit(rng.choice(ab)[1]['genes'].get(details.KEY),c,lib)
                    if inherited is not None and rng.random()>=a.mutation:picked=inherited
                    elif inherited!=picked and picked:changed.append(details.KEY)
                g[details.KEY]=picked
            w=copy.deepcopy(base)
            pos,neg,trace=construct_prompt(g,lib,kind,style,full_body=c.get('full_body',False),portrait_preview=c['quality']=='portrait_preview')
            w['3']['inputs']['text']=pos;w['4']['inputs']['text']=neg;w['14']['inputs'].update(seed=g['seed'],cfg=g['cfg'],steps=g['steps']);w['11']['inputs']['batch_size']=1
            w,quality_info=quality.finalize(c,w)
            sig=signature(w)
            # Exact repeats are intentional in a controlled comparison; never reroll just one variant.
            if sweep or sig not in seen:break
        else:raise ValueError('Unable to find unique generation condition')
        seen.add(sig);old.configure_output(w,c,f'CharacterExplorer/{run}/{name}')
        label=(f"E:{g.get('exposure','非適用')} M:{g.get('mechanical','部位別指定')} | {g['color']} | {g['hairstyle']} / {g['haircolor']} | G:{g['gender']} {g['skincolor']} {g['eyecolor']} | {g.get('outfit','簡単設定')} Q:{g['gearquality']} | 年齢:{g.get('age','-')} 頭身:{g.get('head_ratio','4頭身（画風）' if style=='chibi4' else '-')}" if kind=='character' else f"{kind} | {style} | {g['asset_shape']} | {g['asset_color']} | {g['asset_material']} | Q:{g['gearquality']}")
        if kind=='character':label+=' | 描画:'+g.get('render_style','従来の画風' if style!='pixel' else 'ドット絵優先')
        if c['quality']=='portrait_preview':label='[画風確認] '+label
        m=dict(asset_type=kind,art_style=style,image=name+'.png',status='planned',quality=c['quality'],effective_anatomy=anatomy.effective(g),effective_pose=pg.effective(g,lib.get('independent_pose'),anatomy.effective(g)) if g.get('action_pose')=='independent' else None,seed=g['seed'],cfg=g['cfg'],steps=g['steps'],genes=g,exposure=g.get('exposure'),mechanical=g.get('mechanical'),rating=None,parents=ps,mutations=changed,generation=gen,variant_label=label,parent_label=' / '.join(ps),positive_prompt=pos,negative_prompt=neg,prompt_trace=trace,api_workflow=w,checkpoint=w['17']['inputs']['ckpt_name'],width=quality_info['width'],height=quality_info['height'],quality_details=quality_info,search_seed=search,signature=sig)
        m['temp_cleanup']=old.temp_cleanup.policy(c)
        if 'pose_dynamic' in g:
            from gallery_model import pose_labels
            m['pose_labels']=pose_labels(g,lib.get('independent_pose'))
        if sweep:
            cycle=(i-1)//len(sweep)+1
            m.update(comparison_group=f'{run}/cycle-{cycle:04d}',comparison_run=run,comparison_cycle=cycle,comparison_cycles=count//len(sweep),comparison_field='render_style',comparison_value=g['render_style'],comparison_index=(i-1)%len(sweep)+1,comparison_count=len(sweep))
        m.update(run_id=run,image_id=__import__('uuid').uuid4().hex)
        if profile_data is not None:m['profile_name']=profile_data['name']
        old.save_json(folder/(name+'.json'),m);plans.append(m)
    manifest['planning_complete']=True;old.save_json(manifest_path,manifest)
    return folder,plans

def parser():
    p=argparse.ArgumentParser();p.add_argument('--full-body',action=argparse.BooleanOptionalAction,default=None);p.add_argument('--count',type=int);p.add_argument('--low',type=int);p.add_argument('--high',type=int);p.add_argument('--mech-low',type=int);p.add_argument('--mech-high',type=int)
    p.add_argument('--render-styles',nargs='+')
    p.add_argument('--bodytypes',nargs='+',help=argparse.SUPPRESS) # legacy accepted, no effect
    p.add_argument('--body-preset','--body-presets',dest='body_preset',help='Apply one body preset before individual CLI overrides')
    for k in body_genes.KEYS:p.add_argument('--'+k.replace('_','-')+'s',dest=k+'s',nargs='+')
    for k in CATEGORIES:
        if k=='injury':p.add_argument('--injuries','--injurys',dest='injurys',nargs='+')
        else:p.add_argument('--'+k+'s',nargs='+')
    p.add_argument('--asset-type',choices=assets.TYPES);p.add_argument('--art-style',choices=assets.STYLES);p.add_argument('--asset-shapes',nargs='+');p.add_argument('--asset-colors',nargs='+');p.add_argument('--asset-materials',nargs='+');p.add_argument('--action-poses',nargs='+');p.add_argument('--anatomy-form',choices=anatomy.OPTIONS['form']);p.add_argument('--anatomy-arms',type=int,choices=anatomy.OPTIONS['arms']);p.add_argument('--anatomy-legs',type=int,choices=anatomy.OPTIONS['legs']);p.add_argument('--anatomy-head',choices=anatomy.OPTIONS['head']);p.add_argument('--anatomy-neck',choices=anatomy.OPTIONS['neck']);p.add_argument('--gear-low',type=int);p.add_argument('--gear-high',type=int);p.add_argument('--expression',choices=('standard','fashion','combat'),help=argparse.SUPPRESS);p.add_argument('--gender-low',type=int);p.add_argument('--gender-high',type=int);p.add_argument('--evolve',action='store_true');p.add_argument('--min-rating',type=int,default=4);p.add_argument('--mutation',type=float,default=.25);p.add_argument('--search-seed',type=int);p.add_argument('--allow-duplicates',action='store_true');p.add_argument('--dry-run',action='store_true');p.add_argument('--rate',nargs=2);p.add_argument('--gui',action='store_true');p.add_argument('--profile');p.add_argument('--pose-preset');p.add_argument('--quality',choices=quality.MODES);return p

def main():
    from power import prevent_sleep
    a=parser().parse_args()
    if a.gui:return gui()
    if a.rate:return rate(a.rate[0],int(a.rate[1]))
    if a.profile:
        data=profiles.load(a.profile);folder=profiles.directory(a.profile)
        c,lib,w=data['config'],data['prompts'],data['workflow'];data['name']=a.profile
        with prevent_sleep(not a.dry_run and c.get('prevent_idle_sleep',True)),old.run_lock(folder),old.run_lock(image_store.directory(ROOT)):
            folder,plans=plan(a,(c,lib,w),profile_folder=folder,profile_data=data);print(folder,len(plans),flush=True)
            if not a.dry_run:old._execute_plans(c['server'],folder,plans,c['timeout_seconds'],gpu_config=c.get('gpu_cooling'))
        return
    c,lib=load()
    with prevent_sleep(not a.dry_run and c.get('prevent_idle_sleep',True)),old.run_lock(image_store.directory(ROOT)):
        folder,plans=plan(a);print(folder,len(plans),flush=True)
        if not a.dry_run:old._execute_plans(c['server'],folder,plans,c['timeout_seconds'],gpu_config=c.get('gpu_cooling'))

def gui():
    from explorer_gui import gui as run_gui
    return run_gui()

if __name__=='__main__':main()
