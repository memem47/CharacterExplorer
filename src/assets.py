"""R02/R03: isolated fictional game illustrations and fixed art styles."""
import copy
from pathlib import Path
from paths import workflow_path
TYPES=('character','sword','gun','shield','accessory')
STYLES=('normal','chibi4','pixel')
LABELS=dict(zip(TYPES,('キャラクター','剣','銃','盾','アクセサリ')))
STYLE_LABELS=dict(zip(STYLES,('通常頭身','4頭身','ドット絵')))

def selection(c):
    kind,style=c.get('asset_type','character'),c.get('art_style','normal')
    if kind not in TYPES or style not in STYLES:raise ValueError('Invalid asset type/style')
    return kind,style

def domains(a,c,lib):
    kind,_=selection(c)
    if kind=='character':raise ValueError('Character uses character domains')
    profile=c['asset_profiles'][kind];data=lib['assets'];result={}
    for key,options in [('shape',data['shapes'][kind]),('color',data['colors']),('material',data['materials'])]:
        s=profile[key]
        if s['mode'] not in ('fixed','random'):raise ValueError('Invalid asset selector '+key)
        override=getattr(a,'asset_'+key+'s',None)
        vals=override if override is not None else ([s['value']] if s['mode']=='fixed' else s['candidates'])
        if not vals or any(v not in options for v in vals):raise ValueError('Invalid asset candidates '+key)
        result['asset_'+key]=vals
    s=profile['quality']
    if s['mode'] not in ('fixed','random'):raise ValueError('Invalid asset quality mode')
    lo,hi=(s['value'],s['value']) if s['mode']=='fixed' else (s['min'],s['max'])
    if getattr(a,'gear_low',None) is not None:lo=a.gear_low
    if getattr(a,'gear_high',None) is not None:hi=a.gear_high
    if type(lo)!=int or type(hi)!=int or not 0<=lo<=hi<=100:raise ValueError('Invalid equipment quality range')
    result.update(gearquality=list(range(lo,hi+1)),cfg=c['cfg'],steps=c['steps'])
    return result

def prompt(g,lib,kind,style):
    data=lib['assets']
    pos=['single isolated fictional game equipment illustration',data['shapes'][kind][g['asset_shape']],data['colors'][g['asset_color']],data['materials'][g['asset_material']],data['styles'][style],'entire object visible','centered composition','plain uniform background','clear silhouette','non-functional fantasy prop concept art']
    band=next(b for b in lib['gearquality'] if b['min']<=g['gearquality']<=b['max'])
    pos.extend(band.get('positive_add',[]))
    neg=['person','human','hands holding object','multiple objects','cropped','text','watermark','technical blueprint','assembly diagram','dimensions','photorealistic manufacturing drawing','gore']
    neg.extend(band.get('negative_add',[]))
    return ', '.join(dict.fromkeys(pos)),', '.join(dict.fromkeys(neg))

def character_style(pos,neg,lib,style):
    if style=='normal':return pos,neg
    tags=pos.split(', ')
    if style=='pixel':
        tags=[x for x in tags if x not in ('clean lineart','cel shading')]
        tags.extend(['pixel art full-body character sprite','limited palette','crisp pixel edges'])
        neg+=', smooth gradients, antialiasing'
    else:tags.extend(['adult stylized four-head-tall proportions','large head and compact body','simplified readable silhouette'])
    return ', '.join(tags),neg

def workflow(c,base,root,loader):
    kind,style=selection(c)
    w=copy.deepcopy(base)
    override=c.get('asset_workflows',{}).get(kind+':'+style)
    if override:
        w=loader(workflow_path(root,override))
        return w
    if kind!='character':size=c['asset_resolutions'][style]
    elif style!='normal':size=c['character_style_resolutions'][style]
    else:return w
    if len(size)!=2 or any(type(x)!=int or x<64 or x>8192 or x%8 for x in size):raise ValueError('Invalid asset resolution')
    w['11']['inputs'].update(width=size[0],height=size[1])
    return w
