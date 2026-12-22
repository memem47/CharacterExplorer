"""Independent pose controls and presets. No third-party dependencies."""
import copy

# Numeric controls are sampled as integers, then mapped to bands.
AXES = {'pose_dynamic': '動的度', 'pose_symmetry': '左右対称度', 'pose_body': '身体の向き', 'pose_head': '顔の向き', 'pose_arms': '腕', 'pose_legs': '脚', 'pose_weight': '重心', 'pose_camera': 'カメラ'}
NUM = ('pose_dynamic','pose_symmetry')
OPTIONS = {
 'pose_body': {'front':'front view','left_three_quarter':'three-quarter view facing left','right_three_quarter':'three-quarter view facing right','side':'side view','back':'back view'},
 'pose_head': {'front':'head facing forward','left':'head turned left','right':'head turned right','up':'head tilted upward','down':'head tilted downward'},
 'pose_arms': {'relaxed':'relaxed arms at sides','away':'arms slightly away from torso','hip':'one hand on hip','bent':'one arm bent at elbow','spread':'arms extended sideways','guard':'arms bent in defensive guard','crossed':'crossed arms','raised':'arms raised'},
 'pose_legs': {'together':'feet together','apart':'feet shoulder-width apart','forward':'one foot slightly forward','bent':'knees slightly bent','lunge':'forward lunge stance','stride':'long walking stride'},
 'pose_weight': {'center':'weight evenly distributed','left':'weight on left leg','right':'weight on right leg'},
 'pose_camera': {'level':'eye-level camera','above':'slightly elevated camera','below':'slightly low camera angle'}
}
def fixed(v): return {'mode':'fixed','value':v}
def rand(*v): return {'mode':'random','candidates':list(v)}
def interval(a,b): return {'mode':'random','min':a,'max':b}
def preset(d,s,body,head,arms,legs,weight,camera='level'):
    return dict(zip(AXES,[fixed(x) for x in (d,s,body,head,arms,legs,weight,camera)]))
PRESETS={
 '標準素体':preset(0,100,'front','front','away','apart','center'),
 '自然な立ち姿':preset(30,60,'front','front','relaxed','forward','right'),
 'キャラクター紹介':preset(50,30,'left_three_quarter','front','hip','apart','left'),
 '戦闘態勢':preset(75,35,'right_three_quarter','front','guard','bent','left'),
 'アクション':preset(95,30,'left_three_quarter','front','bent','stride','right'),
 '自然な立ち姿・ランダム':dict(zip(AXES,[interval(20,50),interval(40,80),rand('front','left_three_quarter','right_three_quarter'),rand('front','left','right'),rand('relaxed','away','bent'),rand('apart','forward'),rand('center','left','right'),fixed('level')]))
}
def defaults(): return {'mode':'legacy','axes':copy.deepcopy(PRESETS['自然な立ち姿・ランダム'])}
def settings(c): return copy.deepcopy(c.get('pose_control',defaults()))
def domains(c):
    s=settings(c)
    if s['mode'] not in ('legacy','advanced'): raise ValueError('pose_control.mode')
    if s['mode']=='legacy': return {}
    result={}
    for k in AXES:
        a=s['axes'][k]; mode=a['mode']
        if mode not in ('fixed','random'): raise ValueError(k+': mode')
        if k in NUM:
            l,h=(a['value'],a['value']) if mode=='fixed' else (a['min'],a['max'])
            if type(l)!=int or type(h)!=int or not 0<=l<=h<=100: raise ValueError(k+': 0～100')
            result[k]=list(range(l,h+1))
        else:
            v=[a['value']] if mode=='fixed' else a['candidates']
            if not v or any(x not in OPTIONS[k] for x in v): raise ValueError(k+': invalid candidates')
            result[k]=v
    return result
# Remove ONLY exact known pose constraints, not safety rules concerning sexual content.
REMOVE_POS={'standing','looking at viewer','balanced standing pose','both hands visible','front view','natural standing pose','upright torso','natural balanced posture','both arms slightly away from body'}
REMOVE_NEG={'sitting','kneeling','squatting','crouching','lying down','crossed legs','crossed arms','hands behind back','arms behind back','hidden hands','hands on hips','arms raised','twisted torso','back view','side view','dynamic action pose'}
def apply(g,pos,neg,anatomy=None):
    if 'pose_dynamic' not in g:return
    pos[:]=[x for x in pos if x not in REMOVE_POS];neg[:]=[x for x in neg if x not in REMOVE_NEG]
    d=g['pose_dynamic'];s=g['pose_symmetry']
    if anatomy and anatomy['legs']==0:pos.append('floating chassis in motion' if d>60 else 'stable hovering chassis')
    else:pos.append(('neutral standing pose' if d<=20 else 'relaxed standing pose' if d<=40 else 'expressive upright pose' if d<=60 else 'unarmed combat-ready stance' if d<=80 else 'dynamic full-body action pose'))
    pos.append('symmetrical posture' if s>=80 else 'mostly balanced posture' if s>=60 else 'natural asymmetrical posture' if s>=25 else 'strongly asymmetrical posture')
    excluded=set()
    if anatomy:
        if anatomy['arms']==0:excluded.add('pose_arms')
        if anatomy['legs']!=2:excluded.update(('pose_legs','pose_weight'))
        if anatomy['head']=='absent':excluded.add('pose_head')
    pos.extend(OPTIONS[k][g[k]] for k in OPTIONS if k not in excluded)
    if (not anatomy or anatomy['arms']==2) and g['pose_arms']!='crossed' and g['pose_body']!='back':pos.append('both hands visible')
