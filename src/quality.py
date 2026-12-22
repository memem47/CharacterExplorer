"""R10: fixed run-level quality presets, never inherited or randomized."""
import copy

MODES = ('portrait_preview', 'low', 'standard', 'high', 'ultra')
LABELS = {'portrait_preview': '高速・画風確認（バストアップ）', 'low': '低品質（速度優先）', 'standard': '現状（標準）', 'high': '高品質（長時間）', 'ultra': '最高品質（非常に長時間）'}


def selected(config, override=None):
    mode = override if override is not None else config.get('quality', 'standard')
    if mode not in MODES:
        raise ValueError('Unknown quality preset')
    return mode


def effective(config, workflow, override=None):
    """Return independent copies. Standard preserves existing configuration."""
    c, w = copy.deepcopy(config), copy.deepcopy(workflow)
    mode = selected(c, override)
    c['quality'] = mode
    if mode == 'portrait_preview':
        if c.get('asset_type','character')!='character' or c.get('art_style','normal')=='pixel':
            raise ValueError('高速バストアップはキャラクター（ドット絵以外）専用です')
        preset=c.get('quality_presets',{}).get(mode,{})
        width,height,steps=(preset.get(k,v) for k,v in [('width',512),('height',512),('steps',12)])
        if any(type(v)!=int or not 64<=v<=2048 or v%8 for v in (width,height)) or type(steps)!=int or not 1<=steps<=100:raise ValueError('Invalid portrait preview preset')
        w['11']['inputs'].update(width=width,height=height)
        w['14']['inputs']['steps']=steps;c['steps']=[steps]
        return c,w
    if mode == 'standard':
        return c, w
    default = {'low': (640/832, 16), 'high': (1024/832, 44), 'ultra': (1280/832, 60)}[mode]
    preset = c.get('quality_presets', {}).get(mode, {})
    scale, steps = preset.get('scale', default[0]), preset.get('steps', default[1])
    if type(scale) not in (int, float) or not .125 <= scale <= 4:
        raise ValueError('Quality scale must be between 0.125 and 4')
    if type(steps) is not int or not 1 <= steps <= 10000:
        raise ValueError('Invalid quality steps')
    latent = w['11']['inputs']
    for axis in ('width', 'height'):
        size = max(64, round(latent[axis] * scale / 8) * 8)
        if size > 8192:
            raise ValueError('Quality resolution exceeds 8192')
        latent[axis] = size
    c['steps'] = [steps]
    w['14']['inputs']['steps'] = steps
    return c, w


def finalize(config,workflow):
    """Preserve metadata compatibility without adding any sampling nodes."""
    w=copy.deepcopy(workflow)
    width,height=(w['11']['inputs'][k] for k in ('width','height'))
    return w,dict(method='single_pass',base_width=width,base_height=height,base_steps=w['14']['inputs']['steps'],width=width,height=height,refinement=None)
