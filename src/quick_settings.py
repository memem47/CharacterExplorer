"""Quick UI presets map to existing engine settings; no parallel generation engine."""
import copy
POSES={
 '自然・日常':('standard',('reference','relaxed','walking','seated','kneeling','salute','thinking','greeting','stretching','reading')),
 '印象的・ファッション':('fashion',('runway','editorial','over_shoulder','contrapposto','hand_hip','coat_turn','dance','portrait','hair_adjust','dramatic_profile')),
 '戦闘・アクション':('combat',('guard','punch','kick','dodge','block','charge','leap','landing','parry','counter','brace','retreat','victory','intimidate','rage','knockback','sprint','crouch','sweep','grapple')),
 '多様な姿勢':('fashion',('walking','seated','kneeling','salute','stretching','runway','editorial','over_shoulder','contrapposto','dance','kick','punch','charge','dodge','leap','landing')),
 '標準素体':('standard',('reference',)),
}
CUSTOM='個別設定（詳細）'
OUTFITS={'標準素体':('base_suit',),'軽装':('civilian',),'標準装備':('uniform','combat'),'重装甲':('heavy',),'廃品装備':('salvaged',),'多様な衣装':('civilian','uniform','combat','heavy','salvaged','formal','base_suit')}
MECH={'人間型':('cyborg',0,0,2,2),'軽度サイボーグ':('cyborg',1,33,2,2),'高度サイボーグ':('cyborg',67,99,2,2),'サイボーグ・ランダム':('cyborg',0,100,2,2),'完全ロボット':('robot',100,100,2,2),'多脚ロボット':('walker',100,100,2,6),'浮遊ドローン':('drone',100,100,0,0)}
def selector(values):
    return {'mode':'fixed','value':values[0]} if len(values)==1 else {'mode':'random','candidates':list(values)}
def pose_config(name,lib,style):
    mode,ids=POSES[name]
    if style=='chibi4' and mode=='fashion':mode='standard'
    allowed=('neutral','combat') if mode!='fashion' else ('neutral','fashion','combat')
    keys=[k for k in ids if k in lib and lib[k]['group'] in allowed]
    if not keys:raise ValueError('この画風で選択できる姿勢がありません。別の姿勢スタイルを選択してください。')
    return mode,selector(keys)
def anatomy_config(name):
    form,lo,hi,arms,legs=MECH[name]
    a={'enabled':True,'form':selector((form,)),'arms':selector((arms,)),'legs':selector((legs,)),'head':selector(('present',)),'neck':selector(('present',))}
    for k in ('head','torso','left_arm','right_arm','left_leg','right_leg'):
        a['mech_'+k]={'mode':'fixed','value':lo} if lo==hi else {'mode':'random','min':lo,'max':hi}
    return a
def apply(c,lib,pose=CUSTOM,outfit=CUSTOM,mech=CUSTOM):
    result=copy.deepcopy(c)
    if result['asset_type']!='character':return result
    if pose!=CUSTOM:
        result['expression'],result['action_pose']=pose_config(pose,lib['action_pose'],result['art_style'])
    if outfit!=CUSTOM:
        values=OUTFITS[outfit]
        if any(k not in lib['outfit'] for k in values):raise ValueError('衣装の標準候補がありません。個別設定を使用してください。')
        result['outfit']=selector(values)
    if mech!=CUSTOM:result['anatomy']=anatomy_config(mech)
    return result
def infer(c,lib):
    pose=outfit=mech=CUSTOM
    for name in POSES:
        try:
            mode,s=pose_config(name,lib['action_pose'],c['art_style'])
            if mode==c['expression'] and s==c['action_pose']:pose=name;break
        except ValueError:pass
    for name,values in OUTFITS.items():
        if selector(values)==c['outfit']:outfit=name;break
    for name in MECH:
        if anatomy_config(name)==c['anatomy']:mech=name;break
    return pose,outfit,mech
