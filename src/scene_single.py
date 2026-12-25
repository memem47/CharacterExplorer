"""Optional first-person settings; reuse shared JSON rules without changing CharacterExplorer."""
import copy
import random
import bands
import body_genes
import details
import pose_genes
import explorer

GROUPS={
 '基本外見':{'gender':'性別','age':'年齢','head_ratio':'頭身'},
 '体形':dict(body_genes.LABELS),
 '顔・髪・色':{'face':'表情','hairstyle':'髪型','haircolor':'髪色','eyecolor':'瞳色','skincolor':'肌色'},
 '衣装・装備':{'outfit':'衣装種類','color':'衣装色','material':'材質','exposure':'衣装の露出度','mechanical':'機械化','gearquality':'装備品質','equipment':'装備','injury':'外傷'},
 '姿勢':{'pose':'姿勢設定','action_pose':'ポーズプリセット',**pose_genes.AXES},
 'シーン・演出':{'scene':'場面','effect':'エフェクト'},
 '仕上げ':{**{k:v+'ディテール' for k,v in details.LABELS.items()},'background':'背景','lighting':'照明','style':'描画タッチ','image_quality':'品質タグ'}
}
SWITCHES={'background','lighting','style','image_quality'}
DEFAULT_ON=SWITCHES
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
        vals=[v for v in old.get('values',[]) if v in opts]
        out[k]={'enabled':bool(old.get('enabled',k in DEFAULT_ON)),
                'values':vals or opts[:1]}
    return out

def sample(s,lib,rng):
    selected={}
    for k,v in normalize(s.get('single_settings'),lib).items():
        if v['enabled']:
            selected[k]=rng.choice(v['values']) if v['values'] else True
    return selected

def visible(k,distance):
    if distance=='全身':return True
    if k in ('head_ratio','leg_length','calf_size','thigh_size','pose_legs','pose_weight'):return False
    if distance=='顔アップ' and (k in body_genes.KEYS or k in ('equipment','gearquality','pose','action_pose','pose_arms','pose_body','pose_symmetry','pose_dynamic','outfit','exposure','costume_detail')):return False
    if distance=='胸上' and k in ('waist_size','hip_size','abdomen'):return False
    return True

def apply(p,n,selected,lib,distance):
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
        bp,bn=p.copy(),n.copy()
        explorer.edits(p,rule,'positive');explorer.edits(n,rule,'negative')
        trace.append({'source':k,'value':v,'positive_add':[t for t in p if t not in bp],'positive_remove':[t for t in bp if t not in p],'negative_add':[t for t in n if t not in bn],'negative_remove':[t for t in bn if t not in n]})
    return trace
