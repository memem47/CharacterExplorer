"""Second paired experiment: prompt consistency and native area conditioning."""
import copy
import re
import scene_policy

CODES='GHIJKL'
LABELS=dict(G='従来プロンプト',H='矛盾除去',I='人物簡略化',J='タグ形式',K='撮影範囲',L='領域別条件付け')
# Exact tag matching; preserve all safety tags even if a local safety definition contains a conflict.
def split(text):
    return [t.strip() for t in text.split(',') if t.strip()]

def clean_negative(text,safety,policy=None):
    policy=scene_policy.load() if policy is None else policy
    protected={t.casefold() for t in safety.get('negative_add',[])}
    return ', '.join(t for t in split(text) if t.casefold() not in policy['legacy_trial']['negative_remove'] or t.casefold() in protected)

def compact(text,policy=None):
    policy=scene_policy.load() if policy is None else policy
    # Remove only known redundant or off-frame terms; never truncate arbitrary user attributes.
    return ', '.join(t for t in split(text) if t.casefold() not in policy['compact_remove'])

def tagged(text,policy=None):
    policy=scene_policy.load() if policy is None else policy
    aliases=policy['legacy_trial']['aliases']
    return ', '.join(aliases.get(t.casefold(),t) for t in split(text))

def prompt_variant(code,g,lib,safety,prompt):
    g=copy.deepcopy(g);lib=copy.deepcopy(lib)
    if code=='I':
        for role in ('a','b'):g[role]=compact(g[role],lib['policy'])
    if code=='J':
        for role in ('a','b'):g[role]=tagged(g[role],lib['policy'])
    if code=='K':
        lib['composition'][g['composition']]=lib['policy']['legacy_trial']['strict']
    pos,neg=prompt(g,lib,safety)
    if code!='G':neg=clean_negative(neg,safety,lib['policy'])
    if code=='J':
        # Explicit count only when both descriptions unambiguously indicate adult women or men.
        women=all(re.search(r'\\b(?:adult woman|girl|female)\\b',g[r],re.I) for r in ('a','b'))
        men=all(re.search(r'\\b(?:adult man|boy|male)\\b',g[r],re.I) for r in ('a','b'))
        count=lib['policy']['legacy_trial']['counts']['women' if women else 'men' if men else 'other']
        pos=pos.replace(lib['policy']['role_prefix']['a'],'',1).replace(lib['policy']['role_prefix']['b'],'',1)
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
    global_pos=global_pos.replace(lib['policy']['role_prefix']['a']+', ','').replace(lib['policy']['role_prefix']['b']+', ','')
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

def normal_prompt(g,lib,safety,prompt):
    g=copy.deepcopy(g)
    if g['composition']=='上半身':
        for role in ('a','b'):g[role]=compact(g[role],lib['policy'])
    for role in ('a','b'):
        g[role]=', '.join(lib['policy']['legacy_trial']['adult_replace'].get(t.casefold(),t) for t in split(g[role]))
    pos,neg=prompt(g,lib,safety)
    return g,pos,clean_negative(neg,safety,lib['policy'])

def third_variant(code,g,lib,safety,prompt):
    if code not in THIRD_CODES:raise ValueError('Unknown third trial condition')
    g=copy.deepcopy(g);lib=copy.deepcopy(lib)
    if code in 'NOPQR' and code!='O':
        for role in ('a','b'):g[role]=tagged(g[role],lib['policy'])
    if code in 'OPQR':lib['composition'][g['composition']]=lib['policy']['legacy_trial']['strict']
    g,pos,neg=normal_prompt(g,lib,safety,prompt)
    if code in 'NPQR':
        women=all(lib['policy']['legacy_trial']['women_tag'] in {t.casefold() for t in split(g[r])} for r in ('a','b'))
        men=all(lib['policy']['legacy_trial']['men_tag'] in {t.casefold() for t in split(g[r])} for r in ('a','b'))
        count=lib['policy']['legacy_trial']['counts']['women' if women else 'men' if men else 'other']
        if code=='Q':
            pos=pos.replace(lib['policy']['role_prefix']['a'],lib['policy']['legacy_trial']['left_right']['a'],1).replace(lib['policy']['role_prefix']['b'],lib['policy']['legacy_trial']['left_right']['b'],1)
        else:pos=pos.replace(lib['policy']['role_prefix']['a'],'',1).replace(lib['policy']['role_prefix']['b'],'',1)
        pos=count+', '+pos
    if code=='R':
        protected={t.casefold() for t in safety.get('positive_add',[])}
        redundant=set(lib['policy']['redundant'])
        pos=', '.join(t for t in split(pos) if t.casefold() not in redundant or t.casefold() in protected)
    return g,pos,neg
