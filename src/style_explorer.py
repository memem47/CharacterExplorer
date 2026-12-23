"""Independent style exploration: fixed subject and generation settings, editable style rules."""
import copy, random, uuid, datetime
from pathlib import Path
import settings
import engine
from paths import ROOT, workflow_path

BASE_POS='1girl, solo, adult woman, upper body portrait, bust-up portrait, head and shoulders visible, head fully visible, face fully visible, centered composition, centered head, space above head, upper torso visible, both shoulders visible, looking at viewer, eye-level camera, neutral expression, short dark hair, white background, simple background, masterpiece, best quality, high score, great score'
BASE_NEG='worst quality, low quality, lowres, bad anatomy, multiple characters, extra limbs, bad hands, cropped head, cut off head, cropped face, face partially hidden, out of frame, extreme close-up, close-up of mouth, close-up of neck, head cut by top edge, shoulders cut off, hair covering both eyes, blurry, text, watermark'
FIELDS=('positive_add','positive_remove','negative_add')
HOME=ROOT/'style_explorer'

def tags(text):
    return [t.strip() for t in text.split(',') if t.strip()]

def unique(values):
    return list(dict.fromkeys(values))

def validate_rule(rule):
    if not isinstance(rule,dict) or set(rule)-set(FIELDS):raise ValueError('Invalid render_style rule')
    for v in rule.values():
        if not isinstance(v,list) or any(not isinstance(t,str) or not t.strip() for t in v):raise ValueError('Expected tag list')
    return rule

def definitions(root=ROOT):
    styles=settings.prompt_definition(root,'render_style')
    atoms=settings.prompt_definition(root,'style_atoms')
    if not isinstance(styles,dict) or not styles:raise ValueError('render_style: empty')
    for rule in styles.values():validate_rule(rule)
    if not isinstance(atoms,dict) or not atoms:raise ValueError('style_atoms: empty')
    for axis,choices in atoms.items():
        if not isinstance(choices,dict) or not choices:raise ValueError('style_atoms: '+axis)
        for values in choices.values():validate_rule({'positive_add':values})
    return styles,atoms

def atom_rule(genes,atoms,styles):
    return {'positive_add':unique(t for k,v in genes.items() for t in atoms[k][v]),
            'positive_remove':unique(t for rule in styles.values() for t in rule.get('positive_remove',[])),
            'negative_add':[]}

def candidates(styles,atoms,count,seed,parents=(),mutation=.3):
    rng=random.Random(seed);out=[];seen=set()
    if not 1<=count<=64 or not 0<=mutation<=1:raise ValueError('Invalid count/mutation')
    # Elite rules are retained, then recombination and mutation of named axes.
    for p in parents:
        if len(out)>=count:break
        if p.get('style_genes') and all(k in p['style_genes'] and p['style_genes'][k] in v for k,v in atoms.items()):
            g={k:p['style_genes'][k] for k in atoms};key=tuple(g.values())
            if key not in seen:seen.add(key);out.append((p['variant_label'],atom_rule(g,atoms,styles),g))
    valid=[p['style_genes'] for p in parents if p.get('style_genes') and all(k in p['style_genes'] and p['style_genes'][k] in v for k,v in atoms.items())]
    for _ in range(count*100):
        if len(out)>=count:break
        g={k:(rng.choice(valid)[k] if valid and rng.random()>=mutation else rng.choice(list(v))) for k,v in atoms.items()}
        key=tuple(g.values())
        if key in seen:continue
        seen.add(key);out.append(('組合せ '+str(len(out)+1),atom_rule(g,atoms,styles),g))
    return out

def compose(positive,negative,rule,safety):
    validate_rule(rule)
    pos=[t for t in tags(positive) if t not in rule.get('positive_remove',[])]+rule.get('positive_add',[])
    neg=tags(negative)+rule.get('negative_add',[])
    return ', '.join(unique(pos+safety['positive_add'])),', '.join(unique(neg+safety['negative_add']))

def plan(config,base,opts,choices,safety,folder=None):
    engine.assert_nodes(base)
    width,height,steps,seed=(opts[k] for k in ('width','height','steps','seed'))
    cfg=opts['cfg']
    if any(type(x)!=int or not 64<=x<=2048 or x%8 for x in (width,height)):raise ValueError('解像度は64〜2048の8の倍数')
    if not 1<=steps<=100 or not 0<cfg<=30 or not 0<=seed<2**32:raise ValueError('Invalid steps/CFG/seed')
    if not choices or len(choices)>64:raise ValueError('候補数は1〜64')
    if folder is None:folder=HOME/'sessions'/(datetime.datetime.now().strftime('%Y%m%d_%H%M%S')+'_'+uuid.uuid4().hex[:8])
    folder.mkdir(parents=True,exist_ok=False)
    engine.save_json(folder/'session.json',{'options':opts,'server':config['server'],'workflow':base,'safety':safety,'count':len(choices)})
    plans=[]
    for i,(name,rule,genes) in enumerate(choices,1):
        p,n=compose(opts['positive'],opts['negative'],rule,safety)
        w=copy.deepcopy(base);w['3']['inputs']['text']=p;w['4']['inputs']['text']=n
        w['11']['inputs'].update(width=width,height=height,batch_size=1)
        w['14']['inputs'].update(seed=seed,steps=steps,cfg=cfg)
        stem=f'{i:04d}';w['16']['inputs']['filename_prefix']='StyleExplorer/'+folder.name+'/'+stem
        m=dict(image=stem+'.png',status='planned',variant_label=name,style_rule=rule,style_genes=genes,seed=seed,cfg=cfg,steps=steps,width=width,height=height,checkpoint=w['17']['inputs']['ckpt_name'],rating=None,positive_prompt=p,negative_prompt=n,api_workflow=w)
        engine.save_json(folder/(stem+'.json'),m);plans.append(m)
    return folder,plans

def export_rule(name,rule):
    if not name.strip():raise ValueError('画風名を入力してください')
    return {name.strip():copy.deepcopy(validate_rule(rule))}

def load_session(folder):
    session=settings.read(folder/'session.json')
    rows=[settings.read(p) for p in sorted(folder.glob('[0-9][0-9][0-9][0-9].json'))]
    return session,rows

if __name__=='__main__':
    import sys
    if '--automatic' in sys.argv:
        from style_explorer_gui import gui
    else:
        from style_lab_gui import gui
    gui()
