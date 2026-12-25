"""Second paired experiment: prompt consistency and native area conditioning."""
import copy
import re

CODES='GHIJKL'
LABELS=dict(G='従来プロンプト',H='矛盾除去',I='人物簡略化',J='タグ形式',K='撮影範囲',L='領域別条件付け')
CONFLICTS={'multiple characters','cropped','out of frame','solo','single character','1girl','1boy'}
# Exact tag matching; preserve all safety tags even if a local safety definition contains a conflict.
def split(text):
    return [t.strip() for t in text.split(',') if t.strip()]

def clean_negative(text,safety):
    protected={t.casefold() for t in safety.get('negative_add',[])}
    return ', '.join(t for t in split(text) if t.casefold() not in CONFLICTS or t.casefold() in protected)

def compact(text):
    # Remove only known redundant or off-frame terms; never truncate arbitrary user attributes.
    return ', '.join(t for t in split(text) if t.casefold() not in {'human face','tall black boots','tall white boots','black thigh-high boots','white thigh-high boots'})

def tagged(text):
    aliases={'girl':'adult woman','woman':'adult woman','man':'adult man','boy':'adult man',
             'short silver-white bob':'short white hair, bob cut',
             'elegant opaque black gothic combat dress':'black dress, gothic dress, opaque clothing',
             'elegant opaque white gothic combat dress':'white dress, gothic dress, opaque clothing',
             'long elegant sword':'long sword','slender sword':'sword'}
    return ', '.join(aliases.get(t.casefold(),t) for t in split(text))

def prompt_variant(code,g,lib,safety,prompt):
    g=copy.deepcopy(g);lib=copy.deepcopy(lib)
    if code=='I':
        for role in ('a','b'):g[role]=compact(g[role])
    if code=='J':
        for role in ('a','b'):g[role]=tagged(g[role])
    if code=='K':
        lib['composition'][g['composition']]='medium close two-shot, waist up, both faces large and clearly visible'
    pos,neg=prompt(g,lib,safety)
    if code!='G':neg=clean_negative(neg,safety)
    if code=='J':
        # Explicit count only when both descriptions unambiguously indicate adult women or men.
        women=all(re.search(r'\\b(?:adult woman|girl|female)\\b',g[r],re.I) for r in ('a','b'))
        men=all(re.search(r'\\b(?:adult man|boy|male)\\b',g[r],re.I) for r in ('a','b'))
        count='2girls, adult women' if women else '2boys, adult men' if men else 'two distinct adult characters'
        pos=pos.replace('character A: ','',1).replace('character B: ','',1)
        pos=count+', '+pos
    return g,pos,neg

def regional(w,g,lib,safety,prompt):
    """Native ComfyUI ConditioningSetArea; no custom nodes or second sampling."""
    w=copy.deepcopy(w)
    ids=['9101','9102','9103','9104','9105','9106']
    if any(k in w for k in ids):raise ValueError('Regional conditioning node ID collision')
    # Keep global scene and style conditioning but remove character descriptions from the global text.
    global_g=dict(g,a='',b='')
    global_pos,_=prompt(global_g,lib,safety)
    global_pos=global_pos.replace('character A: , ','').replace('character B: , ','')
    w['3']['inputs']['text']=global_pos
    clip=w['3']['inputs']['clip']
    width=w['11']['inputs']['width'];height=w['11']['inputs']['height'];half=width//16*8
    for role,encode,area,x,size in (('a','9101','9103',0,half),('b','9102','9104',half,width-half)):
        text=g[role]+', '+', '.join(safety.get('positive_add',[]))
        w[encode]={'class_type':'CLIPTextEncode','inputs':{'clip':clip,'text':text}}
        w[area]={'class_type':'ConditioningSetArea','inputs':{'conditioning':[encode,0],'width':size,'height':height,'x':x,'y':0,'strength':1.0}}
    w['9105']={'class_type':'ConditioningCombine','inputs':{'conditioning_1':['3',0],'conditioning_2':['9103',0]}}
    w['9106']={'class_type':'ConditioningCombine','inputs':{'conditioning_1':['9105',0],'conditioning_2':['9104',0]}}
    w['14']['inputs']['positive']=['9106',0]
    return w,{'global':global_pos,'left':w['9101']['inputs']['text'],'right':w['9102']['inputs']['text'],'split_x':half,'strength':1.0}

THIRD_CODES='MNOPQR'
THIRD_LABELS=dict(M='簡略基準',N='タグ形式',O='腰上構図',P='タグ＋腰上',Q='左右位置明示',R='共通タグ簡略')
STRICT='medium close two-shot, waist up, both faces large and clearly visible'

def normal_prompt(g,lib,safety,prompt):
    g=copy.deepcopy(g)
    if g['composition']=='上半身':
        for role in ('a','b'):g[role]=compact(g[role])
    for role in ('a','b'):
        g[role]=', '.join({'girl':'adult woman','boy':'adult man'}.get(t.casefold(),t) for t in split(g[role]))
    pos,neg=prompt(g,lib,safety)
    return g,pos,clean_negative(neg,safety)

def third_variant(code,g,lib,safety,prompt):
    if code not in THIRD_CODES:raise ValueError('Unknown third trial condition')
    g=copy.deepcopy(g);lib=copy.deepcopy(lib)
    if code in 'NOPQR' and code!='O':
        for role in ('a','b'):g[role]=tagged(g[role])
    if code in 'OPQR':lib['composition'][g['composition']]=STRICT
    g,pos,neg=normal_prompt(g,lib,safety,prompt)
    if code in 'NPQR':
        women=all('adult woman' in {t.casefold() for t in split(g[r])} for r in ('a','b'))
        men=all('adult man' in {t.casefold() for t in split(g[r])} for r in ('a','b'))
        count='2girls, adult women' if women else '2boys, adult men' if men else 'two distinct adult characters'
        if code=='Q':
            pos=pos.replace('character A: ','on the left, ',1).replace('character B: ','on the right, ',1)
        else:pos=pos.replace('character A: ','',1).replace('character B: ','',1)
        pos=count+', '+pos
    if code=='R':
        protected={t.casefold() for t in safety.get('positive_add',[])}
        redundant={'finely drawn facial features','well-defined facial features','high score','great score','studio-like clean white backdrop'}
        pos=', '.join(t for t in split(pos) if t.casefold() not in redundant or t.casefold() in protected)
    return g,pos,neg
