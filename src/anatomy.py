"""Independent anatomy genes. Sampled genes remain intact; effective anatomy is normalized."""
import copy
PARTS=('head','torso','left_arm','right_arm','left_leg','right_leg')
OPTIONS={'form':('cyborg','robot','drone','walker'),'arms':(0,2,4,6),'legs':(0,2,4,6,8),'neck':('present','absent'),'head':('present','absent')}
NUMBERS=tuple('mech_'+p for p in PARTS)
LABELS={'form':'身体構造','arms':'腕の本数','legs':'脚の本数','neck':'首','head':'頭部','mech_head':'顔・頭部','mech_torso':'胴体','mech_left_arm':'左腕','mech_right_arm':'右腕','mech_left_leg':'左脚','mech_right_leg':'右脚'}
def domains(c):
    s=c.get('anatomy',{})
    if not s.get('enabled',False):return {}
    result={}
    for k in (*OPTIONS,*NUMBERS):
        a=s[k];mode=a['mode']
        if mode not in ('fixed','random'):raise ValueError('anatomy: invalid mode '+k)
        if k in NUMBERS:
            lo,hi=(a['value'],a['value']) if mode=='fixed' else (a['min'],a['max'])
            if type(lo)!=int or type(hi)!=int or not 0<=lo<=hi<=100:raise ValueError('anatomy: invalid range '+k)
            vals=list(range(lo,hi+1))
        else:
            vals=[a['value']] if mode=='fixed' else a['candidates']
            if not vals or any(type(v)!=type(OPTIONS[k][0]) or v not in OPTIONS[k] for v in vals):raise ValueError('anatomy: invalid candidates '+k)
        result['anatomy_'+k]=vals
    return result

def effective(g):
    if 'anatomy_form' not in g:return None
    a={k:g['anatomy_'+k] for k in (*OPTIONS,*NUMBERS)}
    # Unusual topology always denotes manufactured machinery, never injury.
    if a['form']=='drone':a['legs']=0
    if a['form']=='walker' and a['legs']<4:a['legs']=4
    if a['head']=='absent':a['neck']='absent'
    if a['form']!='cyborg' or a['arms']!=2 or a['legs']!=2 or a['head']=='absent' or a['neck']=='absent':
        if a['form']=='cyborg':a['form']='robot'
        for k in NUMBERS:a[k]=100
    if a['head']=='absent':a['mech_head']=None
    for group in ('arm','leg'):
        if a[group+'s']==0:
            for side in ('left','right'):a['mech_'+side+'_'+group]=None
    return a

def skip_category(k,a):
    if a is None:return False
    if a['form']!='cyborg':
        return k in ('skincolor','hairstyle','haircolor','eyecolor','face','bodytype','outfit','pose')
    if a['mech_head']==100:
        return k in ('hairstyle','haircolor','face','eyecolor')
    return False

def skip_number(k,a):
    if a is None:return False
    if k=='mechanical':return True
    return a['form']!='cyborg' and k in ('gender','exposure','gearquality')

def apply(a,lib,pos,neg):
    if a is None:return
    pos.extend(lib['forms'][a['form']])
    if a['form']!='cyborg':
        pos.extend(['non-biological manufactured machine','integrated opaque mechanical exterior','intact machine design'])
        neg.extend(['organic anatomy','blood','injury','gore'])
    if a['head']=='absent':pos.append('headless manufactured chassis')
    if a['neck']=='absent':pos.append('neckless mechanical chassis')
    for k in ('arms','legs'):
        n=a[k]
        pos.append(f'exactly {n} mechanical {k}' if n else f'purpose-built chassis without {k}')
    for p in PARTS:
        n=a['mech_'+p]
        if n is not None:
            band=next(b for b in lib['bands'] if b['min']<=n<=b['max'])
            pos.append(band['text'].format(part=lib['parts'][p]))
    if a['arms']>2:neg[:]=[x for x in neg if x not in ('extra arms','extra limbs','bad anatomy')]
    if a['legs']>2:neg[:]=[x for x in neg if x not in ('extra legs','extra limbs','bad anatomy')]
