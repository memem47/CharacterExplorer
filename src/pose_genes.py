"""Independent pose controls and presets. No third-party dependencies."""
import copy

# Numeric controls are sampled as integers, then mapped to bands.
AXES = {'pose_dynamic': '動的度', 'pose_symmetry': '左右対称度', 'pose_body': '身体の向き', 'pose_head': '顔の向き', 'pose_arms': '腕', 'pose_legs': '脚', 'pose_weight': '重心', 'pose_camera': 'カメラ'}
NUM = ('pose_dynamic','pose_symmetry')
import bands
import settings as _settings
from paths import REPO as _REPO
_DEFAULT=_settings.read(_REPO/'defaults/prompts/independent_pose.json')
OPTIONS={k:{n:v['prompt'] for n,v in items.items()} for k,items in _DEFAULT['options'].items()}
LABELS={k:{n:v['label'] for n,v in items.items()} for k,items in _DEFAULT['options'].items()}
def definition(lib=None):
    return _DEFAULT if lib is None else lib
def axis_bands(k,lib=None):
    return definition(lib)['dynamic' if k=='pose_dynamic' else 'symmetry']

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
PRESETS['ダイナミック・ランダム']=dict(zip(AXES,[
    interval(70,100),interval(10,45),
    rand('left_three_quarter','right_three_quarter','left_profile','right_profile','rear_left','rear_right','twist_left','twist_right','lean_forward'),
    rand(*OPTIONS['pose_head']),
    rand('left_reach','right_reach','left_up','right_up','diagonal','one_back','swing','fists','punch_left','punch_right','block_high','block_low','asymmetric'),
    rand('wide','left_lunge','right_lunge','side_lunge','crouch','one_leg_left','one_leg_right','kick_left','kick_right','run','jump','jump_tuck','landing','step_back'),
    rand('center','left','right','forward','backward','low','airborne'),
    rand('level','above','below','high','low','dutch_left','dutch_right','wide')
]))
PRESETS['全候補・ランダム']=dict(zip(AXES,[interval(0,100),interval(0,100),*(rand(*OPTIONS[k]) for k in AXES if k not in NUM)]))
PRESETS['優雅・ランダム']=dict(zip(AXES,[interval(30,75),interval(10,55),rand('left_three_quarter','right_three_quarter','rear_left','rear_right','twist_left','twist_right'),rand('over_left','over_right','tilt_left','tilt_right','front'),rand('left_hip','right_hip','hair','diagonal','left_up','right_up','asymmetric'),rand('left_forward','right_forward','cross_ankles','stride','side_lunge'),rand('left','right','center'),rand('level','above','below','dutch_left','dutch_right')]))
AIRBORNE={'jump','jump_tuck'}
NONSTANDING={'left_knee','right_knee','both_knees','crouch','squat','seated',*AIRBORNE}
SUPPORT={'left_knee':'right','right_knee':'left','one_leg_left':'left','one_leg_right':'right','kick_left':'right','kick_right':'left','left_lunge':'left','right_lunge':'right'}
ASYMMETRIC_ARMS={'hip','bent','left_hip','right_hip','left_reach','right_reach','left_up','right_up','one_back','punch_left','punch_right','salute','chin','hair','wave','asymmetric'}
def effective(g,lib=None,anatomy=None):
    """Resolve only conflicting descriptive tags; never modify sampled genes."""
    if 'pose_dynamic' not in g:return {}
    e={k:g[k] for k in AXES}
    legs=e['pose_legs'];arms=e['pose_arms']
    # A known airborne/running/kicking action cannot be motionless.
    # Preserve the original sampled gene; raise only the effective intensity.
    if (not anatomy or anatomy['legs']==2) and legs in (*AIRBORNE,'run','kick_left','kick_right','landing'):
        e['pose_dynamic']=max(e['pose_dynamic'],61)
    if legs in AIRBORNE:e['pose_weight']='airborne'
    elif legs in SUPPORT:e['pose_weight']=SUPPORT[legs]
    elif legs in ('crouch','squat','landing'):e['pose_weight']='low'
    elif legs in ('seated','both_knees'):e['pose_weight']='center'
    elif e['pose_weight']=='airborne':e['pose_weight']='center'
    if ((not anatomy or anatomy['arms']==2) and arms in ASYMMETRIC_ARMS) or ((not anatomy or anatomy['legs']==2) and (legs in SUPPORT or legs in ('stride','run','side_lunge','step_back','forward','left_forward','right_forward'))):
        e['pose_symmetry']=min(e['pose_symmetry'],55)
    return e

def defaults(): return {'mode':'legacy','axes':copy.deepcopy(PRESETS['自然な立ち姿・ランダム'])}
def settings(c): return copy.deepcopy(c.get('pose_control',defaults()))
def domains(c,lib=None):
    s=settings(c)
    if s['mode'] not in ('legacy','advanced'): raise ValueError('pose_control.mode')
    if s['mode']=='legacy': return {}
    result={}
    for k in AXES:
        a=s['axes'][k]; mode=a['mode']
        if mode not in ('fixed','random'): raise ValueError(k+': mode')
        if k in NUM:
            result[k]=bands.domains(a,axis_bands(k,lib))
        else:
            v=[a['value']] if mode=='fixed' else a['candidates']
            if not v or any(x not in definition(lib)['options'][k] for x in v): raise ValueError(k+': invalid candidates')
            result[k]=v
    return result
# Remove ONLY exact known pose constraints, not safety rules concerning sexual content.
REMOVE_POS={'standing','looking at viewer','balanced standing pose','both hands visible','front view','natural standing pose','upright torso','natural balanced posture','both arms slightly away from body','relaxed standing pose','confident natural posture','feet together','standing pose'}
REMOVE_NEG={'sitting','kneeling','squatting','crouching','lying down','crossed legs','crossed arms','hands behind back','arms behind back','hidden hands','hands on hips','arms raised','twisted torso','back view','side view','dynamic action pose'}
def apply(g,pos,neg,anatomy=None,lib=None):
    if 'pose_dynamic' not in g:return
    pos[:]=[x for x in pos if x not in REMOVE_POS];neg[:]=[x for x in neg if x not in REMOVE_NEG]
    lib=definition(lib)
    g=effective(g,lib,anatomy)
    d=g['pose_dynamic'];s=g['pose_symmetry']
    movement=bands.find(lib['dynamic'],d)['positive_add']
    if anatomy and anatomy['legs']==0:
        pos.append(lib['conditional']['floating_dynamic' if d>60 else 'floating_stable'])
    elif g['pose_legs'] in NONSTANDING and (not anatomy or anatomy['legs']==2) and any('standing' in t.lower() or 'upright' in t.lower() for t in movement):
        # Compatibility for older local definitions that prescribe a standing pose.
        pos.append(lib['conditional']['nonstanding_dynamic' if d>60 else 'nonstanding_stable'])
    else:pos.extend(movement)
    pos.extend(bands.find(lib['symmetry'],s)['positive_add'])
    excluded=set()
    if anatomy:
        if anatomy['arms']==0:excluded.add('pose_arms')
        if anatomy['legs']!=2:excluded.update(('pose_legs','pose_weight'))
        if anatomy['head']=='absent' or anatomy['neck']=='absent':excluded.add('pose_head')
    pos.extend(lib['options'][k][g[k]]['prompt'] for k in lib['options'] if k not in excluded)
    if (not anatomy or anatomy['arms']==2) and g['pose_arms'] not in ('crossed','behind') and g['pose_body'] not in ('back','rear_left','rear_right'):pos.append(lib['conditional']['hands'])
