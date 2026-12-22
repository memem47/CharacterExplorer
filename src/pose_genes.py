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
EXTRA_OPTIONS = {
  "pose_body": {
    "left_profile": "left profile view",
    "right_profile": "right profile view",
    "rear_left": "rear three-quarter view from left",
    "rear_right": "rear three-quarter view from right",
    "twist_left": "torso rotated left",
    "twist_right": "torso rotated right",
    "lean_forward": "torso leaning forward",
    "lean_back": "torso leaning backward",
    "lean_left": "torso leaning left",
    "lean_right": "torso leaning right"
  },
  "pose_head": {
    "over_left": "looking over left shoulder",
    "over_right": "looking over right shoulder",
    "tilt_left": "head tilted left",
    "tilt_right": "head tilted right",
    "chin_tuck": "chin tucked",
    "chin_raise": "chin raised",
    "diagonal_up": "looking diagonally upward",
    "diagonal_down": "looking diagonally downward"
  },
  "pose_arms": {
    "left_hip": "left hand on hip",
    "right_hip": "right hand on hip",
    "both_hips": "both hands on hips",
    "left_reach": "left arm reaching forward",
    "right_reach": "right arm reaching forward",
    "left_up": "left arm raised overhead",
    "right_up": "right arm raised overhead",
    "diagonal": "arms extended diagonally",
    "one_back": "one arm extended backward",
    "swing": "arms swinging in motion",
    "fists": "both fists raised in guard",
    "punch_left": "left fist extended in a punch",
    "punch_right": "right fist extended in a punch",
    "block_high": "forearms raised in high defensive block",
    "block_low": "arms held low in defensive block",
    "salute": "one hand raised in salute",
    "chin": "one hand near chin",
    "hair": "one hand adjusting hair",
    "wave": "one hand waving",
    "reach_up": "both arms reaching upward",
    "behind": "hands held behind back",
    "asymmetric": "one arm raised and the other extended sideways"
  },
  "pose_legs": {
    "wide": "wide planted stance",
    "left_forward": "left foot forward",
    "right_forward": "right foot forward",
    "left_lunge": "deep left forward lunge",
    "right_lunge": "deep right forward lunge",
    "side_lunge": "deep lateral lunge",
    "left_knee": "kneeling on left knee",
    "right_knee": "kneeling on right knee",
    "both_knees": "kneeling on both knees",
    "crouch": "low crouching pose",
    "squat": "deep squat",
    "seated": "seated upright on a bench",
    "cross_ankles": "ankles crossed while standing",
    "one_leg_left": "balancing on left leg with right knee lifted",
    "one_leg_right": "balancing on right leg with left knee lifted",
    "kick_left": "left leg extended in a martial arts kick",
    "kick_right": "right leg extended in a martial arts kick",
    "run": "running stride",
    "jump": "both feet airborne in a jump",
    "jump_tuck": "airborne with knees tucked",
    "landing": "deep bent knees on landing",
    "step_back": "one foot stepping backward"
  },
  "pose_weight": {
    "forward": "weight shifted forward",
    "backward": "weight shifted backward",
    "low": "low center of gravity",
    "left_to_right": "weight transferring from left to right",
    "right_to_left": "weight transferring from right to left",
    "airborne": "airborne body with no grounded weight"
  },
  "pose_camera": {
    "high": "high-angle full-body camera",
    "low": "low-angle full-body camera",
    "bird": "near overhead full-body view",
    "worm": "ground-level full-body view",
    "dutch_left": "slightly tilted camera counterclockwise",
    "dutch_right": "slightly tilted camera clockwise",
    "wide": "wide-angle full-body composition",
    "tele": "telephoto full-body composition"
  }
}
LABELS = {
  "pose_body": {
    "front": "正面",
    "left_three_quarter": "左斜め",
    "right_three_quarter": "右斜め",
    "side": "側面",
    "back": "背面",
    "left_profile": "左側面",
    "right_profile": "右側面",
    "rear_left": "左後方",
    "rear_right": "右後方",
    "twist_left": "左にひねる",
    "twist_right": "右にひねる",
    "lean_forward": "前傾",
    "lean_back": "後傾",
    "lean_left": "左に傾く",
    "lean_right": "右に傾く"
  },
  "pose_head": {
    "front": "正面",
    "left": "左",
    "right": "右",
    "up": "上",
    "down": "下",
    "over_left": "左肩越し",
    "over_right": "右肩越し",
    "tilt_left": "左に傾げる",
    "tilt_right": "右に傾げる",
    "chin_tuck": "顎を引く",
    "chin_raise": "顎を上げる",
    "diagonal_up": "斜め上",
    "diagonal_down": "斜め下"
  },
  "pose_arms": {
    "relaxed": "自然に下ろす",
    "away": "少し開く",
    "hip": "片手を腰",
    "bent": "片腕を曲げる",
    "spread": "左右に広げる",
    "guard": "防御",
    "crossed": "腕組み",
    "raised": "両腕を上げる",
    "left_hip": "左手を腰",
    "right_hip": "右手を腰",
    "both_hips": "両手を腰",
    "left_reach": "左腕を前へ",
    "right_reach": "右腕を前へ",
    "left_up": "左腕を上へ",
    "right_up": "右腕を上へ",
    "diagonal": "斜めに広げる",
    "one_back": "片腕を後方へ",
    "swing": "腕を振る",
    "fists": "拳を構える",
    "punch_left": "左拳の突き",
    "punch_right": "右拳の突き",
    "block_high": "上段防御",
    "block_low": "下段防御",
    "salute": "敬礼",
    "chin": "顎に手",
    "hair": "髪を整える",
    "wave": "手を振る",
    "reach_up": "両腕を伸ばす",
    "behind": "背中側に両手",
    "asymmetric": "左右非対称の腕"
  },
  "pose_legs": {
    "together": "足を揃える",
    "apart": "肩幅",
    "forward": "片足前",
    "bent": "軽く膝を曲げる",
    "lunge": "踏み込み",
    "stride": "大股歩き",
    "wide": "大きく開く",
    "left_forward": "左足前",
    "right_forward": "右足前",
    "left_lunge": "左踏み込み",
    "right_lunge": "右踏み込み",
    "side_lunge": "横踏み込み",
    "left_knee": "左膝立ち",
    "right_knee": "右膝立ち",
    "both_knees": "両膝立ち",
    "crouch": "しゃがむ",
    "squat": "スクワット",
    "seated": "座る",
    "cross_ankles": "足首を交差",
    "one_leg_left": "左足立ち",
    "one_leg_right": "右足立ち",
    "kick_left": "左脚の蹴り",
    "kick_right": "右脚の蹴り",
    "run": "疾走",
    "jump": "跳躍",
    "jump_tuck": "膝を曲げて跳躍",
    "landing": "着地",
    "step_back": "後退"
  },
  "pose_weight": {
    "center": "中央",
    "left": "左足",
    "right": "右足",
    "forward": "前方重心",
    "backward": "後方重心",
    "low": "低重心",
    "left_to_right": "左から右へ",
    "right_to_left": "右から左へ",
    "airborne": "空中"
  },
  "pose_camera": {
    "level": "目線",
    "above": "軽い俯瞰",
    "below": "軽い仰角",
    "high": "高い俯瞰",
    "low": "低い仰角",
    "bird": "真上寄り",
    "worm": "地面付近",
    "dutch_left": "左傾斜",
    "dutch_right": "右傾斜",
    "wide": "広角",
    "tele": "望遠"
  }
}
for _axis, _options in EXTRA_OPTIONS.items():
    OPTIONS[_axis].update(_options)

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
def effective(g):
    """Resolve only conflicting descriptive tags; never modify sampled genes."""
    if 'pose_dynamic' not in g:return {}
    e={k:g[k] for k in AXES}
    legs=e['pose_legs'];arms=e['pose_arms']
    if legs in AIRBORNE:e['pose_weight']='airborne'
    elif legs in SUPPORT:e['pose_weight']=SUPPORT[legs]
    elif legs in ('crouch','squat','landing'):e['pose_weight']='low'
    elif legs in ('seated','both_knees'):e['pose_weight']='center'
    elif e['pose_weight']=='airborne':e['pose_weight']='center'
    if arms in ASYMMETRIC_ARMS or legs in SUPPORT or legs in ('stride','run','side_lunge','step_back','forward','left_forward','right_forward'):
        e['pose_symmetry']=min(e['pose_symmetry'],55)
    return e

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
REMOVE_POS={'standing','looking at viewer','balanced standing pose','both hands visible','front view','natural standing pose','upright torso','natural balanced posture','both arms slightly away from body','relaxed standing pose','confident natural posture','feet together','standing pose'}
REMOVE_NEG={'sitting','kneeling','squatting','crouching','lying down','crossed legs','crossed arms','hands behind back','arms behind back','hidden hands','hands on hips','arms raised','twisted torso','back view','side view','dynamic action pose'}
def apply(g,pos,neg,anatomy=None):
    if 'pose_dynamic' not in g:return
    pos[:]=[x for x in pos if x not in REMOVE_POS];neg[:]=[x for x in neg if x not in REMOVE_NEG]
    g=effective(g)
    d=g['pose_dynamic'];s=g['pose_symmetry']
    if anatomy and anatomy['legs']==0:pos.append('floating chassis in motion' if d>60 else 'stable hovering chassis')
    elif g['pose_legs'] in NONSTANDING and (not anatomy or anatomy['legs']==2):
        pos.append('dynamic full-body action pose' if d>60 else 'expressive full-body pose')
    else:pos.append(('neutral standing pose' if d<=20 else 'relaxed standing pose' if d<=40 else 'expressive upright pose' if d<=60 else 'unarmed combat-ready stance' if d<=80 else 'dynamic full-body action pose'))
    pos.append('symmetrical posture' if s>=80 else 'mostly balanced posture' if s>=60 else 'natural asymmetrical posture' if s>=25 else 'strongly asymmetrical posture')
    excluded=set()
    if anatomy:
        if anatomy['arms']==0:excluded.add('pose_arms')
        if anatomy['legs']!=2:excluded.update(('pose_legs','pose_weight'))
        if anatomy['head']=='absent' or anatomy['neck']=='absent':excluded.add('pose_head')
    pos.extend(OPTIONS[k][g[k]] for k in OPTIONS if k not in excluded)
    if (not anatomy or anatomy['arms']==2) and g['pose_arms'] not in ('crossed','behind') and g['pose_body'] not in ('back','rear_left','rear_right'):pos.append('both hands visible')
