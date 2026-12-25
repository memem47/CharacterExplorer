"""Optional first-person settings; reuse shared JSON rules without changing CharacterExplorer."""
import copy
import random
import bands
import body_genes
import details
import pose_genes
import explorer
import scene_policy

PORTRAIT_LABELS={"face_shape":"輪郭","eye_shape":"目の形","iris_pattern":"虹彩","pupil_shape":"瞳孔","eyebrows":"眉","eyelashes":"まつ毛","nose_shape":"鼻","mouth_shape":"口・唇","skin_detail":"肌の特徴","bangs":"前髪","hair_texture":"髪質","gaze":"視線","head_angle":"顔の角度","head_accessory":"顔周りの装飾","neckwear":"首元"}
FACIAL_LABELS={'face':'表情','expression_intensity':'表情の強さ','eye_state':'目の開き方','mouth_state':'口の状態','brow_state':'眉の状態','cheek_state':'頬の状態'}
FACIAL_DETAIL=set(FACIAL_LABELS)-{'face','expression_intensity'}
FACE_FINE={'iris_pattern','pupil_shape','nose_shape','mouth_shape','eyelashes','skin_detail','face_detail','eye_detail','hair_detail'}
FACE_CORE={'gender','age','face','hairstyle','haircolor','eyecolor','skincolor','face_shape','eye_shape','eyebrows','bangs','hair_texture','gaze','head_angle','head_accessory','pose_head'}
GROUPS={
 '基本外見':{'gender':'性別','age':'年齢','head_ratio':'頭身'},
 '体形':dict(body_genes.LABELS),
 '対人アクション':{'first_person_action':'プレイヤーと対象のアクション'},
 '表情':dict(FACIAL_LABELS),
 '顔・髪・色':{'hairstyle':'髪型','haircolor':'髪色','eyecolor':'瞳色','skincolor':'肌色','face_shape':'輪郭','eye_shape':'目の形','bangs':'前髪','hair_texture':'髪質'},
 '顔パーツ':{k:PORTRAIT_LABELS[k] for k in ('iris_pattern','pupil_shape','eyebrows','eyelashes','nose_shape','mouth_shape','skin_detail','head_accessory','gaze','head_angle')},
 '衣装・装備':{'outfit':'衣装種類','color':'衣装色','material':'材質','exposure':'衣装の露出度','mechanical':'機械化','gearquality':'装備品質','equipment':'装備','injury':'外傷','neckwear':'首元'},
 '姿勢':{'pose':'姿勢設定','action_pose':'ポーズプリセット',**pose_genes.AXES},
 'シーン・演出':{'scene':'場面','effect':'エフェクト'},
 '仕上げ':{**{k:v+'ディテール' for k,v in details.LABELS.items()},'background':'背景','lighting':'照明','style':'描画タッチ','image_quality':'品質タグ'}
}
SWITCHES={'background','lighting','style','image_quality','portrait_free_text'}
GROUPS['基本外見']['portrait_free_text']='人物Aの自由記述・名前付き設定を使用'
DEFAULT_ON=SWITCHES-{'portrait_free_text'}
ORDER=tuple(k for group in GROUPS.values() for k in group)
NUM=set(explorer.NUMBERS)|set(pose_genes.NUM)

def choices(lib,k):
    if k in SWITCHES:return []
    if k in pose_genes.NUM:return list(range(0,101,10))
    if k in pose_genes.AXES:return list(lib['independent_pose']['options'][k])
    if k in NUM:return [bands.name(b) for b in lib[k]]
    if k=='action_pose':return [n for n in lib[k] if n!='independent']
    return list(lib[k])

def normalize(raw,lib):
    raw=raw if isinstance(raw,dict) else {}
    out={}
    for k in ORDER:
        opts=choices(lib,k);old=raw.get(k,{})
        if not isinstance(old,dict):old={}
        raw_values=old.get('values',[])
        vals=[v for v in raw_values if v in opts] if isinstance(raw_values,list) else []
        enabled=old.get('enabled',k in DEFAULT_ON)
        # Explicitly empty selection is intentional; missing or obsolete candidates repair to the default.
        values=[] if isinstance(raw_values,list) and not raw_values and 'values' in old else list(dict.fromkeys(vals)) or opts[:1]
        out[k]={'enabled':enabled if isinstance(enabled,bool) else k in DEFAULT_ON,
                'values':values}
    return out

def sample(s,lib,rng):
    selected={}
    for k,v in normalize(s.get('single_settings'),lib).items():
        if v['enabled'] and (v['values'] or k in SWITCHES):
            selected[k]=rng.choice(v['values']) if v['values'] else True
    return selected

def visible(k,distance):
    if k=='first_person_action':return True
    if k in FACIAL_DETAIL:return distance in ('顔アップ','胸上')
    if k=='expression_intensity':return distance in ('顔アップ','胸上','腰上')
    if k=='portrait_free_text':return distance=='胸上'
    if distance=='顔アップ':
        return k in FACE_CORE|FACE_FINE|SWITCHES
    if distance=='胸上':
        return k not in {'head_ratio','hip_size','waist_size','abdomen','leg_length','calf_size','thigh_size','pose_legs','pose_weight','pose_camera','action_pose','pose','exposure','gearquality','equipment','injury','mechanical','mechanical_detail','weathering'} and k not in FACE_FINE-{'skin_detail'}
    if distance=='腰上' and k in FACE_FINE:return False
    if distance=='全身' and k in FACE_FINE:return False
    return _legacy_visible(k,distance)

def _legacy_visible(k,distance):
    if distance=='全身':return True
    if k in ('head_ratio','leg_length','calf_size','thigh_size','pose_legs','pose_weight'):return False
    if distance=='顔アップ' and (k in body_genes.KEYS or k in ('equipment','gearquality','pose','action_pose','pose_arms','pose_body','pose_symmetry','pose_dynamic','outfit','exposure','costume_detail')):return False
    if distance=='胸上' and k in ('waist_size','hip_size','abdomen'):return False
    return True

def apply(p,n,selected,lib,distance,policy=None):
    policy=scene_policy.load() if policy is None else policy
    trace=[]
    preset='action_pose' in selected and visible('action_pose',distance)
    for k in ORDER:
        if k not in selected or k in SWITCHES:continue
        if not visible(k,distance) or (preset and (k=='pose' or k in pose_genes.AXES)):
            trace.append({'source':k,'status':'skipped'});continue
        v=selected[k]
        if k=='action_pose':rule={'positive_add':[lib[k][v]['prompt']]}
        elif k in pose_genes.NUM:rule=bands.find(pose_genes.axis_bands(k,lib['independent_pose']),v)
        elif k in pose_genes.AXES:rule={'positive_add':[lib['independent_pose']['options'][k][v]['prompt']]}
        elif k in NUM:rule=bands.find(lib[k],v,bands.mechanical_minimum(lib[k]) if k=='mechanical' else 0)
        else:rule=lib[k][v]
        if k=='first_person_action':rule={name:tags for name,tags in rule.items() if name!='label'}
        if k in ('gaze','head_angle','pose_head'):
            if k=='pose_head' and 'head_angle' in selected:continue
            if k=='gaze':p[:]=[t for t in p if t not in policy['framing_remove']['gaze']]
        bp,bn=p.copy(),n.copy()
        explorer.edits(p,rule,'positive');explorer.edits(n,rule,'negative')
        trace.append({'source':k,'value':v,'positive_add':[t for t in p if t not in bp],'positive_remove':[t for t in bp if t not in p],'negative_add':[t for t in n if t not in bn],'negative_remove':[t for t in bn if t not in n]})
    return trace
