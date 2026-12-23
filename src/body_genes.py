"""Optional adult character proportion genes; definitions are editable JSON."""
KEYS=('muscle','chest_size','waist_size','hip_size','thigh_size','shoulder_width','arm_size','calf_size','abdomen','leg_length','body_mass')
LABELS={'muscle':'筋肉量','chest_size':'胸部の体格','waist_size':'腰の太さ','hip_size':'骨盤幅・臀部の体格','thigh_size':'太腿の太さ','shoulder_width':'肩幅','arm_size':'腕の太さ','calf_size':'ふくらはぎ','abdomen':'腹部の体格','leg_length':'脚の長さ','body_mass':'全体の肉付き'}
DEFAULT='指定なし'
PRESET='body_preset'

def preset_values(lib,name):
    rule=lib[PRESET][name]
    if not isinstance(rule,dict) or set(rule)!=set(KEYS):raise ValueError('body_preset: 全11軸を指定してください: '+name)
    for k,v in rule.items():
        if not isinstance(v,str) or v not in lib[k]:raise ValueError('body_preset: 未定義の候補 '+name+' / '+k+' / '+str(v))
    return dict(rule)

def apply_preset(config,lib,name):
    for k,v in preset_values(lib,name).items():config[k]={'mode':'fixed','value':v}
    config.pop(PRESET,None)
    return config

def migrate(config,lib):
    # Old fixed presets become ordinary axis selectors; explicit detail choices win.
    old=config.pop(PRESET,None)
    if not old or old.get('mode')!='fixed' or old.get('value',DEFAULT)==DEFAULT:return config
    name=old['value']
    if name not in lib.get(PRESET,{}):return config
    for k,v in preset_values(lib,name).items():
        if config.get(k,{'mode':'fixed','value':DEFAULT})=={'mode':'fixed','value':DEFAULT}:config[k]={'mode':'fixed','value':v}
    return config

def validate(lib):
    if PRESET in lib:
        if not isinstance(lib[PRESET],dict) or not lib[PRESET]:raise ValueError('body_preset: empty definition')
        for name in lib[PRESET]:preset_values(lib,name)
    for k in KEYS:
        if k not in lib:continue
        choices=lib[k]
        if not isinstance(choices,dict) or DEFAULT not in choices or choices[DEFAULT]!={}:
            raise ValueError(k+': 指定なし must be an empty rule')
        for name,rule in choices.items():
            if not isinstance(rule,dict) or set(rule)-{'positive_add','positive_remove','negative_add','negative_remove'}:
                raise ValueError(k+': invalid rule '+name)
            if any(not isinstance(v,list) or any(not isinstance(t,str) for t in v) for v in rule.values()):
                raise ValueError(k+': expected tag lists '+name)

def domains(config,lib,args):
    result={}
    for k in KEYS:
        if k not in lib:continue
        s=config.get(k,{'mode':'fixed','value':DEFAULT})
        if s['mode'] not in ('fixed','random'):raise ValueError(k+': invalid mode')
        vals=getattr(args,k+'s',None)
        if vals is None:vals=[s['value']] if s['mode']=='fixed' else s.get('candidates',[])
        if not vals or any(v not in lib[k] for v in vals):raise ValueError(k+': invalid candidates')
        # Do not consume random numbers for the default no-op setting.
        if vals!=[DEFAULT]:result[k]=vals
    return result

def applied(g,lib,a):
    if a is not None and a['form']!='cyborg':return
    if a is None and g.get('mechanical')==100:return
    for k in KEYS:
        name=g.get(k,DEFAULT)
        if k not in lib or name==DEFAULT:continue
        if a is not None:
            if k in ('chest_size','waist_size','hip_size','abdomen','body_mass','muscle','shoulder_width') and a.get('mech_torso')==100:continue
            if k=='arm_size' and a.get('mech_left_arm')==a.get('mech_right_arm')==100:continue
            if k in ('thigh_size','calf_size','leg_length') and a.get('mech_left_leg')==a.get('mech_right_leg')==100:continue
        yield k,name,lib[k][name]
